"""JSON configuration loader with safe local-only defaults."""

import json
import os
import re

from .storage import StoragePaths
from .desktop_guard import normalize_guard
from .resource_admission import normalize_concurrency
from .runtime import create_runtime
from .runtime_contract import RuntimeAdapterError

DEFAULT_CONFIG = {
    "execution": {"mode": "local-only", "cloud_enabled": False},
    "ollama": {"base_url": os.environ.get("OLLAMA_HOST", "http://127.0.0.1:11434"),
               "allowed_models": []},
}


def _normalize_routing(config):
    section = config.get("routing", {})
    if not isinstance(section, dict) or set(section) - {"gpu_pci_addresses"}:
        raise ValueError("Routing must contain only a GPU PCI address mapping.")
    mapping = section.get("gpu_pci_addresses", {})
    if not isinstance(mapping, dict):
        raise ValueError("GPU PCI addresses must be a mapping.")
    normalized = {}
    for name, address in mapping.items():
        if (name not in config["runtimes"] or not isinstance(address, str)
                or not re.fullmatch(r"[0-9a-fA-F]{4}:[0-9a-fA-F]{2}:[0-9a-fA-F]{2}[.][0-7]", address)):
            raise ValueError("Invalid runtime or PCI address in routing configuration.")
        normalized[name] = address.lower()
    if len(set(normalized.values())) != len(normalized):
        raise ValueError("Automatic routing requires distinct GPU PCI addresses.")
    config["routing"] = {"gpu_pci_addresses": normalized}
    config["desktop_guard"] = normalize_guard(
        config.get("desktop_guard", {}), normalized, config["runtimes"])
    config["concurrency"] = normalize_concurrency(config.get("concurrency", {}), config)
    return config


def _normalize_ollama(config):
    section = config["ollama"]
    if "runtimes" not in section:
        if "default_runtime" in section:
            raise ValueError("Default runtime requires a named runtime mapping.")
        if not isinstance(section["base_url"], str):
            raise ValueError("Ollama base_url must be a local endpoint string.")
        client = create_runtime(base_url=section["base_url"], allowed_models=section["allowed_models"])
        config["runtimes"] = {"default": {
            "base_url": client.base_url, "allowed_models": list(section["allowed_models"])}}
        config["default_runtime"] = "default"
        config["legacy_ollama"] = True
        return _normalize_routing(config)

    runtimes = section["runtimes"]
    default = section.get("default_runtime")
    if not isinstance(runtimes, dict) or not 1 <= len(runtimes) <= 8:
        raise ValueError("Configure between one and eight named runtimes.")
    if not isinstance(default, str) or default not in runtimes:
        raise ValueError("Default runtime must name a configured runtime.")
    normalized = {}
    endpoints = set()
    for name, settings in runtimes.items():
        if not re.fullmatch(r"[a-z][a-z0-9_-]{0,31}", name):
            raise ValueError("Invalid runtime identifier.")
        if (not isinstance(settings, dict)
                or set(settings) - {"base_url", "allowed_models"}
                or not isinstance(settings.get("base_url"), str)
                or not isinstance(settings.get("allowed_models", []), list)):
            raise ValueError("Each runtime requires a local base_url and optional allowed_models list.")
        client = create_runtime(base_url=settings["base_url"], allowed_models=settings.get("allowed_models", []))
        endpoint = (client.host, client.port)
        if endpoint in endpoints:
            raise ValueError("Named runtimes must have distinct loopback endpoints.")
        endpoints.add(endpoint)
        normalized[name] = {"base_url": client.base_url,
                            "allowed_models": list(settings.get("allowed_models", []))}
    config["runtimes"] = normalized
    config["default_runtime"] = default
    config["legacy_ollama"] = False
    return _normalize_routing(config)


def select_runtime(config, name=None):
    selected = config["default_runtime"] if name is None else name
    if not isinstance(selected, str) or selected not in config["runtimes"]:
        raise ValueError("Unknown local runtime.")
    return selected, config["runtimes"][selected]


def probe_runtimes(config):
    results = {}
    for name, settings in config["runtimes"].items():
        try:
            status = create_runtime(**settings).status()
        except (RuntimeAdapterError, ValueError) as exc:
            status = {"state": "unavailable", "error": str(exc)}
        results[name] = {**status, "runtime": name, "base_url": settings["base_url"]}
    return results


def load_config(paths=None):
    storage = paths or StoragePaths.from_environment()
    storage.require_ready("config")
    config_path = storage.config_dir / "config.json"
    if config_path.is_symlink():
        raise ValueError("Configuration file must not be a symbolic link.")
    if not config_path.exists():
        config = json.loads(json.dumps(DEFAULT_CONFIG))
        return _normalize_ollama(config)
    try:
        loaded = json.loads(config_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"Cannot read configuration file: {config_path}") from exc
    if not isinstance(loaded, dict):
        raise ValueError("Configuration root must be a JSON object.")
    explicit = loaded.get("ollama")
    if isinstance(explicit, dict) and "runtimes" in explicit:
        if set(explicit) != {"runtimes", "default_runtime"}:
            raise ValueError("Named runtime configuration cannot mix legacy Ollama settings.")
    merged = json.loads(json.dumps(DEFAULT_CONFIG))
    for section, values in loaded.items():
        if section in {"execution", "ollama"} and not isinstance(values, dict):
            raise ValueError(f"Configuration section '{section}' must be an object.")
        if isinstance(values, dict) and isinstance(merged.get(section), dict):
            merged[section].update(values)
        else:
            merged[section] = values
    merged["execution"]["mode"] = "local-only"
    merged["execution"]["cloud_enabled"] = False
    return _normalize_ollama(merged)
