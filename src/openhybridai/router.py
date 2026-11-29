"""Explicitly opted-in local routing using independent PCI telemetry."""

import math

from .config import probe_runtimes
from .resources import collect_resources
from .runtime import local_model_name


class RoutingError(RuntimeError):
    pass


def choose_runtime(config, model, statuses, snapshot, validated_backends):
    """Rank eligible, historically validated endpoints, without sending a prompt."""
    if not local_model_name(model):
        raise ValueError("An explicit local model name:tag is required.")
    mapping = config["routing"]["gpu_pci_addresses"]
    gpus = {gpu["pci_address"]: gpu for gpu in snapshot["gpus"]}
    candidates = []
    for name, address in mapping.items():
        if model not in config["runtimes"][name]["allowed_models"]:
            continue
        status = statuses.get(name, {})
        if (status.get("state") != "available" or model not in status.get("authorized_models", [])
                or status.get("validation_key") not in validated_backends):
            continue
        gpu = gpus.get(address, {})
        utilization = gpu.get("utilization_percent")
        total, used = gpu.get("vram_total_bytes"), gpu.get("vram_used_bytes")
        if (gpu.get("status") not in {"available", "partial"}
                or not isinstance(utilization, (int, float)) or not math.isfinite(utilization)
                or not 0 <= utilization <= 100
                or not isinstance(total, int) or not isinstance(used, int)
                or not 0 <= used < total):
            continue
        candidates.append((utilization, -(total - used),
                           name != config["default_runtime"], name))
    if not candidates:
        raise RoutingError("No eligible validated local runtime with known GPU telemetry.")
    return min(candidates)[-1]


def route_local(config, model, validated_backends):
    if not local_model_name(model):
        raise ValueError("An explicit local model name:tag is required.")
    if not config["routing"]["gpu_pci_addresses"]:
        raise RoutingError("Automatic routing requires explicit runtime-to-PCI mappings.")
    return choose_runtime(config, model, probe_runtimes(config), collect_resources(),
                          validated_backends)
