"""JSON configuration loader with safe local-only defaults."""

import json
import os
import re
from dataclasses import asdict
from pathlib import Path

from .storage import StoragePaths
from .desktop_guard import normalize_guard
from .resource_admission import normalize_concurrency
from .runtime import create_runtime
from .runtime_contract import RuntimeAdapterError
from .lifecycle import LlamaServerManager, LlamaServerSpec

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


_MANAGED_SPEC_FIELDS = frozenset(LlamaServerSpec.__dataclass_fields__)
_MANAGED_REQUIRED = _MANAGED_SPEC_FIELDS | {"engine", "gpu_pci_address"}


def _normalize_managed(config, storage):
    """Validate declarations without inspecting hardware, hashing files or starting servers.

    Keep declarations separate from the Ollama selection and routing registry.
    """
    section = config.get("managed_runtimes", {})
    if not isinstance(section, dict) or len(section) > 8:
        raise ValueError("Configure at most eight managed runtimes.")
    normalized = {}
    addresses = set()
    devices = set()
    assets = Path(os.path.abspath(storage.assets_dir))
    for name, settings in section.items():
        if (not isinstance(name, str)
                or not re.fullmatch(r"[a-z][a-z0-9_-]{0,31}", name)
                or name in config["runtimes"]):
            raise ValueError("Invalid or conflicting managed runtime identifier.")
        if (not isinstance(settings, dict)
                or not _MANAGED_REQUIRED <= set(settings)
                or set(settings) - (_MANAGED_REQUIRED | {"startup_timeout", "cuda_cache_enabled"})
                or settings["engine"] != "llama.cpp"):
            raise ValueError("Managed runtime requires an explicit llama.cpp specification.")
        fields = {key: settings[key] for key in _MANAGED_SPEC_FIELDS}
        spec = LlamaServerSpec(**fields)
        model = Path(spec.model_file)
        if model == assets or not model.is_relative_to(assets):
            raise ValueError("Managed model must be inside configured assets.")
        address = settings["gpu_pci_address"]
        if (not isinstance(address, str)
                or not re.fullmatch(r"[0-9a-fA-F]{4}:[0-9a-fA-F]{2}:[0-9a-fA-F]{2}[.][0-7]", address)):
            raise ValueError("Managed runtime requires an explicit GPU PCI address.")
        address = address.lower()
        if spec.backend == "vulkan" and spec.device != address:
            raise ValueError("Vulkan device and declared GPU PCI address must match.")
        device_key = (spec.backend, spec.device.lower())
        if address in addresses or device_key in devices:
            raise ValueError("Managed runtimes must declare distinct GPU addresses and devices.")
        timeout = settings.get("startup_timeout", 240)
        if type(timeout) is not int or not 1 <= timeout <= 600:
            raise ValueError("Invalid managed runtime startup timeout.")
        cache_enabled = settings.get("cuda_cache_enabled", False)
        if type(cache_enabled) is not bool or (cache_enabled and spec.backend != "cuda"):
            raise ValueError("Persistent CUDA cache requires an explicit CUDA opt-in.")
        addresses.add(address)
        devices.add(device_key)
        normalized[name] = {
            "engine": "llama.cpp", **asdict(spec),
            "gpu_pci_address": address, "startup_timeout": timeout,
            "cuda_cache_enabled": cache_enabled,
        }
    config["managed_runtimes"] = normalized
    return _normalize_managed_execution(config)


def _normalize_managed_execution(config):
    section = config.get("managed_execution", {})
    if not isinstance(section, dict) or set(section) - {"enabled", "startup_budgets", "mixed_concurrency", "resident_idle_seconds"}:
        raise ValueError("Invalid managed_execution configuration.")
    enabled = section.get("enabled", False)
    budgets = section.get("startup_budgets", {})
    mixed = section.get("mixed_concurrency", False)
    idle_seconds = section.get("resident_idle_seconds", 0)
    if type(idle_seconds) is not int or not 0 <= idle_seconds <= 30:
        raise ValueError("Managed idle retention must be an integer from 0 to 30 seconds.")
    if idle_seconds and not (enabled is True and mixed is True):
        raise ValueError("Managed residency requires explicit mixed concurrency.")
    if type(enabled) is not bool or type(mixed) is not bool or not isinstance(budgets, dict):
        raise ValueError("Invalid managed execution settings.")
    for name, budget in budgets.items():
        if (name not in config["managed_runtimes"] or not isinstance(budget, dict)
                or set(budget) != {"ram_mib", "vram_mib"}
                or any(type(v) is not int or not 1 <= v <= 1048576
                       for v in budget.values())):
            raise ValueError("Managed startup requires explicit positive RAM and VRAM budgets.")
    if enabled:
        guard = config["desktop_guard"]
        if (not guard["enabled"] or not guard["adaptive_enabled"]
                or config["concurrency"]["enabled"] != mixed
                or not config["managed_runtimes"]
                or set(budgets) != set(config["managed_runtimes"])):
            raise ValueError("Managed execution requires adaptive Desktop Guard, matching admission mode and all startup budgets.")
    if mixed and (not enabled or not config["concurrency"]["enabled"]):
        raise ValueError("Mixed concurrency requires both managed and parallel execution enabled.")
    if mixed:
        mapped = set(config["routing"]["gpu_pci_addresses"].values())
        if len(mapped) != 2 or any(s["gpu_pci_address"] not in mapped
                                   for s in config["managed_runtimes"].values()):
            raise ValueError("Mixed concurrency requires two mapped Ollama GPUs and managed alternatives on them.")
    config["managed_execution"] = {"enabled": enabled, "mixed_concurrency": mixed,
                                   "resident_idle_seconds": idle_seconds,
                                   "startup_budgets": {name: dict(b) for name, b in budgets.items()}}
    return config


def select_managed_runtime(config, name):
    """Explicit internal selection; no default or fallback."""
    runtimes = config.get("managed_runtimes", {})
    if not isinstance(name, str) or name not in runtimes:
        raise ValueError("Unknown managed runtime.")
    return name, dict(runtimes[name])


def create_managed_runtime(config, name, paths, *, runtime_dir):
    """Construct a stopped manager only; caller must authorize startup and dispatch.

    The PCI declaration is not hardware evidence. The supervised dispatch
    integration must verify device identity before starting.
    """
    _, settings = select_managed_runtime(config, name)
    spec = LlamaServerSpec(**{key: settings[key] for key in _MANAGED_SPEC_FIELDS})
    return LlamaServerManager(spec, paths, runtime_dir=runtime_dir,
                              startup_timeout=settings["startup_timeout"],
                              cuda_cache_enabled=settings.get("cuda_cache_enabled", False))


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
        return _normalize_managed(_normalize_ollama(config), storage)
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
    return _normalize_managed(_normalize_ollama(merged), storage)
