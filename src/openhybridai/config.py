"""JSON configuration loader with safe local-only defaults."""

import json
import os

from .storage import StoragePaths
from .runtime import OllamaClient

DEFAULT_CONFIG = {
    "execution": {"mode": "local-only", "cloud_enabled": False},
    "ollama": {"base_url": os.environ.get("OLLAMA_HOST", "http://127.0.0.1:11434"),
               "allowed_models": []},
}


def load_config(paths=None):
    storage = paths or StoragePaths.from_environment()
    storage.require_ready("config")
    config_path = storage.config_dir / "config.json"
    if config_path.is_symlink():
        raise ValueError("Configuration file must not be a symbolic link.")
    if not config_path.exists():
        config = json.loads(json.dumps(DEFAULT_CONFIG))
        OllamaClient(config["ollama"]["base_url"], allowed_models=config["ollama"]["allowed_models"])
        return config
    try:
        loaded = json.loads(config_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"Cannot read configuration file: {config_path}") from exc
    if not isinstance(loaded, dict):
        raise ValueError("Configuration root must be a JSON object.")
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
    OllamaClient(merged["ollama"]["base_url"], allowed_models=merged["ollama"]["allowed_models"])
    return merged
