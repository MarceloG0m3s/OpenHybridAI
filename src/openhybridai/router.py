"""Explicitly opted-in local routing using independent PCI telemetry."""

import math
from datetime import datetime, timedelta, timezone

from .config import probe_runtimes
from .resources import collect_resources
from .desktop_guard import evaluate_guard
from .runtime import create_runtime, local_model_name
from .runtime_contract import RuntimeAdapterError


class RoutingError(RuntimeError):
    pass


def _resident_hint(report, model, now):
    """Conservative ranking hint, never a memory reservation or a lease."""
    if not isinstance(report, dict) or report.get("state") != "available":
        return False
    entries = report.get("models")
    if (not isinstance(entries, list) or len(entries) != 1
            or report.get("reported_model_count") != 1 or report.get("omitted_model_count") != 0):
        return False
    entry = entries[0]
    if (not isinstance(entry, dict) or entry.get("name") != model
            or entry.get("authorized") is not True):
        return False
    try:
        expiry = datetime.fromisoformat(entry["expires_at"])
        return expiry.tzinfo is not None and expiry > now + timedelta(seconds=10)
    except (KeyError, TypeError, ValueError, OverflowError):
        return False


def choose_runtime(config, model, statuses, snapshot, validated_backends, *,
                   residency=None, priority=None, now=None):
    """Rank eligible, historically validated endpoints, without sending a prompt."""
    if not local_model_name(model):
        raise ValueError("An explicit local model name:tag is required.")
    mapping = config["routing"]["gpu_pci_addresses"]
    gpus = {gpu["pci_address"]: gpu for gpu in snapshot["gpus"]}
    candidates = []
    resident_mode = residency is not None
    if resident_mode:
        guard = config["desktop_guard"]
        if not guard["enabled"] or not guard["adaptive_enabled"]:
            raise RoutingError("Resident preference requires adaptive Desktop Guard.")
        now = now if now is not None else datetime.now(timezone.utc)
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
        hint = False
        if resident_mode:
            if evaluate_guard(config, name, priority, snapshot):
                continue
            if config["concurrency"]["enabled"]:
                # Automatic routing holds the exclusive admission slot, so
                # no other API reservations exist. The real reserve still
                # checks full budgets and fresh telemetry under its lock.
                budget = config["concurrency"]["runtime_budgets"][name]
                memory = snapshot["memory"]
                mib = 1024 * 1024
                if (memory["available_bytes"] < (guard["min_available_ram_mib"] + budget["ram_mib"]) * mib
                        or total - used < (guard["min_free_vram_mib"] + budget["vram_mib"]) * mib):
                    continue
            hint = _resident_hint(residency.get(name), model, now)
        candidates.append((utilization, not hint, -(total - used),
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


def route_resident(config, model, validated_backends, priority):
    """Opt-in API ranking only; preserve full safety checks and reservations."""
    if not local_model_name(model):
        raise ValueError("An explicit local model name:tag is required.")
    guard = config["desktop_guard"]
    if not guard["enabled"] or not guard["adaptive_enabled"]:
        raise RoutingError("Resident preference requires adaptive Desktop Guard.")
    if not config["routing"]["gpu_pci_addresses"]:
        raise RoutingError("Automatic routing requires explicit runtime-to-PCI mappings.")
    statuses = probe_runtimes(config)
    reports = {}
    for name in config["routing"]["gpu_pci_addresses"]:
        status = statuses.get(name, {})
        if (model not in config["runtimes"][name]["allowed_models"]
                or status.get("state") != "available"
                or model not in status.get("authorized_models", [])
                or status.get("validation_key") not in validated_backends):
            continue
        try:
            reports[name] = create_runtime(**config["runtimes"][name]).residency()
        except (RuntimeAdapterError, ValueError):
            # An unavailable hint must never create a warm-memory discount.
            pass
    # Collect hardware readings after the potentially slow backend probes.
    return choose_runtime(config, model, statuses, collect_resources(),
                          validated_backends, residency=reports, priority=priority)
