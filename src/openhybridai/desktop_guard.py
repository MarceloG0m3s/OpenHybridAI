"""Opt-in, pre-dispatch resource-pressure checks; no hardware control."""

import re

_DEFAULTS = {
    "enabled": False,
    "adaptive_enabled": False,
    "sample_interval_seconds": 5,
    "background_recovery_samples": 2,
    "opportunistic_recovery_samples": 3,
    "desktop_gpu_pci_address": None,
    "min_available_ram_mib": 2048,
    "min_free_vram_mib": 512,
    "max_gpu_temperature_c": 85,
    "max_gpu_hotspot_c": 95,
    "max_gpu_memory_temperature_c": 95,
    "max_desktop_gpu_utilization_percent": 70,
    "max_cpu_utilization_percent": 90,
    "max_swap_used_percent": 90,
}
_RANGES = {
    "sample_interval_seconds": (2, 60),
    "background_recovery_samples": (1, 20),
    "opportunistic_recovery_samples": (1, 20),
    "min_available_ram_mib": (1, 1048576),
    "min_free_vram_mib": (1, 1048576),
    "max_gpu_temperature_c": (1, 100),
    "max_gpu_hotspot_c": (1, 110),
    "max_gpu_memory_temperature_c": (1, 110),
    "max_desktop_gpu_utilization_percent": (1, 100),
    "max_cpu_utilization_percent": (1, 100),
    "max_swap_used_percent": (1, 100),
}
_MIB = 1024 * 1024


def normalize_guard(section, mappings, runtimes):
    """Reject invalid configuration, even when the feature is disabled."""
    if not isinstance(section, dict) or set(section) - set(_DEFAULTS):
        raise ValueError("Invalid desktop_guard configuration.")
    settings = {**_DEFAULTS, **section}
    if type(settings["enabled"]) is not bool:
        raise ValueError("desktop_guard.enabled must be a boolean.")
    if type(settings["adaptive_enabled"]) is not bool:
        raise ValueError("desktop_guard.adaptive_enabled must be a boolean.")
    if settings["adaptive_enabled"] and not settings["enabled"]:
        raise ValueError("Adaptive admission requires Desktop Guard enabled.")
    address = settings["desktop_gpu_pci_address"]
    if address is not None:
        if not isinstance(address, str) or not re.fullmatch(
                r"[0-9a-fA-F]{4}:[0-9a-fA-F]{2}:[0-9a-fA-F]{2}[.][0-7]", address):
            raise ValueError("Invalid desktop GPU PCI address.")
        settings["desktop_gpu_pci_address"] = address.lower()
    for key, (low, high) in _RANGES.items():
        value = settings[key]
        if type(value) is not int or not low <= value <= high:
            raise ValueError(f"Invalid desktop_guard limit: {key}.")
    if settings["opportunistic_recovery_samples"] < settings["background_recovery_samples"]:
        raise ValueError("Opportunistic recovery must be at least background recovery.")
    if settings["enabled"] and (address is None or set(mappings) != set(runtimes)):
        raise ValueError("Enabled Desktop Guard requires a desktop PCI address and mappings for every runtime.")
    return settings


def _valid(value, low=0, high=2**63-1):
    return type(value) in (int, float) and low <= value <= high


def _object(value):
    return value if isinstance(value, dict) else {}


def _thermal(gpu, settings, prefix):
    reasons = []
    if gpu.get("status") not in ("available", "partial"):
        return [prefix + "_telemetry_unknown"]
    for metric, limit, mandatory in (
        ("temperature_c", "max_gpu_temperature_c", True),
        ("hotspot_c", "max_gpu_hotspot_c", False),
        ("memory_temperature_c", "max_gpu_memory_temperature_c", False),
    ):
        value = gpu.get(metric)
        if value is None and not mandatory:
            continue
        if not _valid(value, 0, 150):
            reasons.append(prefix + "_" + metric + "_unknown")
        elif value >= settings[limit]:
            reasons.append(prefix + "_" + metric + "_high")
    return reasons


def unique_gpu_readings(readings):
    """Index unambiguous canonical PCI readings; duplicates are unknown."""
    result, duplicates = {}, set()
    if isinstance(readings, list):
        for reading in readings:
            if not isinstance(reading, dict):
                continue
            address = reading.get("pci_address")
            if not isinstance(address, str) or not re.fullmatch(
                    r"[0-9a-fA-F]{4}:[0-9a-fA-F]{2}:[0-9a-fA-F]{2}[.][0-7]", address):
                continue
            address = address.lower()
            if address in result:
                duplicates.add(address)
            result[address] = reading
    return {address: reading for address, reading in result.items()
            if address not in duplicates}


def evaluate_guard(config, runtime, priority, snapshot):
    """Return fixed reason codes for refusing new work; empty means allowed.

    The snapshot is a heuristic, not a reservation or proof of hardware safety.
    """
    settings = config["desktop_guard"]
    if not settings["enabled"]:
        return []
    if priority not in ("foreground", "background", "opportunistic"):
        raise ValueError("Invalid guard priority.")
    if not isinstance(snapshot, dict):
        return ["telemetry_unavailable"]
    reasons = []
    memory = _object(snapshot.get("memory"))
    available, total = memory.get("available_bytes"), memory.get("total_bytes")
    if not (_valid(total, 1) and _valid(available, 0, total)):
        reasons.append("ram_unknown")
    elif available < settings["min_available_ram_mib"] * _MIB:
        reasons.append("ram_low")

    readings = snapshot.get("gpus")
    gpus = unique_gpu_readings(readings)
    target_address = config["routing"]["gpu_pci_addresses"].get(runtime)
    target = gpus.get(target_address, {})
    reasons.extend(_thermal(target, settings, "target"))
    total, used = target.get("vram_total_bytes"), target.get("vram_used_bytes")
    if not (_valid(total, 1) and _valid(used, 0, total)):
        reasons.append("target_vram_unknown")
    elif total - used < settings["min_free_vram_mib"] * _MIB:
        reasons.append("target_vram_low")

    if priority != "foreground":
        cpu = _object(snapshot.get("cpu")).get("utilization_percent")
        if not _valid(cpu, 0, 100):
            reasons.append("cpu_unknown")
        elif cpu >= settings["max_cpu_utilization_percent"]:
            reasons.append("cpu_high")
        swap_total, swap_used = memory.get("swap_total_bytes"), memory.get("swap_used_bytes")
        if not (_valid(swap_total) and _valid(swap_used, 0, swap_total)):
            reasons.append("swap_unknown")
        elif swap_total and 100 * swap_used / swap_total >= settings["max_swap_used_percent"]:
            reasons.append("swap_occupancy_high")
        desktop_address = settings["desktop_gpu_pci_address"]
        desktop = gpus.get(desktop_address, {})
        if desktop_address != target_address:
            reasons.extend(_thermal(desktop, settings, "desktop"))
        utilization = desktop.get("utilization_percent")
        if desktop.get("status") not in ("available", "partial") or not _valid(utilization, 0, 100):
            reasons.append("desktop_utilization_unknown")
        elif utilization >= settings["max_desktop_gpu_utilization_percent"]:
            reasons.append("desktop_utilization_high")
    return reasons
