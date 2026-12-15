"""Read-only, best-effort resource telemetry, independent of runtime routing."""

import csv
import math
import re
import shutil
import subprocess
import time
from datetime import datetime, timezone
from pathlib import Path

from .discovery import WINDOWS, _discover_gpus, _read_text, windows_memory

_GPU_FIELDS = ("utilization_percent", "vram_total_bytes", "vram_used_bytes",
               "temperature_c", "hotspot_c", "memory_temperature_c",
               "power_w", "power_limit_w")
_NVIDIA_FIELDS = ("pci.bus_id", "utilization.gpu", "memory.total", "memory.used",
                  "temperature.gpu", "power.draw", "power.limit")


def _number(value, minimum=0, maximum=None):
    try:
        number = float(value)
    except (TypeError, ValueError, OverflowError):
        return None
    if not math.isfinite(number) or number < minimum or (maximum is not None and number > maximum):
        return None
    return number


def _integer(value):
    try:
        number = int(value)
    except (TypeError, ValueError, OverflowError):
        return None
    return number if number >= 0 else None


def _scaled(value, factor, minimum=0, maximum=None):
    number = _number(value)
    if number is None:
        return None
    return _number(number * factor, minimum, maximum)


def _pci_address(value):
    match = re.fullmatch(r"([0-9a-fA-F]{4,8}):([0-9a-fA-F]{2}):([0-9a-fA-F]{2})\.([0-7])", value.strip())
    if not match or int(match[1], 16) > 65535:
        return None
    return f"{int(match[1], 16):04x}:{match[2].lower()}:{match[3].lower()}.{match[4]}"


def _cpu_counters(proc_root):
    text = _read_text(proc_root / "stat")
    if not text:
        return None
    fields = text.splitlines()[0].split()
    if len(fields) < 5 or fields[0] != "cpu":
        return None
    counters = [_integer(value) for value in fields[1:9]]
    if any(value is None for value in counters):
        return None
    # Guest counters are already included in user/nice. Idle includes iowait.
    return sum(counters), counters[3] + (counters[4] if len(counters) > 4 else 0)


def _cpu_percent(first, last):
    if first is None or last is None:
        return None
    total, idle = last[0] - first[0], last[1] - first[1]
    if total <= 0 or idle < 0 or idle > total:
        return None
    return round(100 * (total - idle) / total, 2)


def _memory(proc_root):
    values = {}
    for line in (_read_text(proc_root / "meminfo") or "").splitlines():
        parts = line.split()
        if len(parts) == 3 and parts[2] == "kB":
            number = _integer(parts[1])
            if number is not None:
                values[parts[0].rstrip(":")] = number * 1024
    total, available = values.get("MemTotal"), values.get("MemAvailable")
    swap_total, swap_free = values.get("SwapTotal"), values.get("SwapFree")
    if total is not None and (total == 0 or (available is not None and available > total)):
        available = None
    if swap_total is not None and swap_free is not None and swap_free > swap_total:
        swap_free = None
    return {"total_bytes": total, "available_bytes": available,
            "used_bytes": total - available if total is not None and available is not None else None,
            "swap_total_bytes": swap_total,
            "swap_used_bytes": swap_total - swap_free if swap_total is not None and swap_free is not None else None}


def _nvidia_metrics(binary):
    if not binary:
        return {}, "nvidia-smi unavailable."
    try:
        result = subprocess.run([binary, "--query-gpu=" + ",".join(_NVIDIA_FIELDS),
                                 "--format=csv,noheader,nounits"],
                                capture_output=True, text=True, timeout=3, check=False)
    except (OSError, subprocess.TimeoutExpired, UnicodeError):
        return {}, "nvidia-smi failed or timed out."
    if result.returncode != 0:
        return {}, "nvidia-smi returned an error."
    metrics = {}
    for row in csv.reader(result.stdout.splitlines()):
        if len(row) != len(_NVIDIA_FIELDS):
            continue
        address = _pci_address(row[0])
        if address is None:
            continue
        utilization, total, used, temp, power, limit = row[1:]
        metrics[address] = {
            "utilization_percent": _number(utilization, 0, 100),
            "vram_total_bytes": _integer(total),
            "vram_used_bytes": _integer(used),
            "temperature_c": _number(temp, 0, 150),
            "power_w": _number(power),
            "power_limit_w": _number(limit),
        }
        for field in ("vram_total_bytes", "vram_used_bytes"):
            if metrics[address][field] is not None:
                metrics[address][field] *= 1024 * 1024
    return metrics, None


def _amd_metrics(device):
    metrics = {
        "utilization_percent": _number(_read_text(device / "gpu_busy_percent"), 0, 100),
        "vram_total_bytes": _integer(_read_text(device / "mem_info_vram_total")),
        "vram_used_bytes": _integer(_read_text(device / "mem_info_vram_used")),
    }
    try:
        sensors = sorted((device / "hwmon").iterdir())
    except OSError:
        sensors = []
    power_source = None
    for sensor in sensors:
        if _read_text(sensor / "name") != "amdgpu":
            continue
        labels = {"edge": "temperature_c", "junction": "hotspot_c", "mem": "memory_temperature_c"}
        for label_path in sorted(sensor.glob("temp*_label")):
            field = labels.get((_read_text(label_path) or "").lower())
            if field:
                input_path = sensor / label_path.name.replace("_label", "_input")
                value = _scaled(_read_text(input_path), 0.001, 0, 150)
                if value is not None:
                    metrics[field] = value
        for filename in ("power1_average", "power1_input"):
            value = _scaled(_read_text(sensor / filename), 0.000001)
            if value is not None:
                metrics["power_w"] = value
                power_source = filename
                break
        metrics["power_limit_w"] = _scaled(_read_text(sensor / "power1_cap"), 0.000001)
        break
    return metrics, power_source


def collect_resources(*, proc_root=Path("/proc"), sys_root=Path("/sys"),
                      cpu_sample_seconds=0.2):
    """Collect fresh readings. Unknown values remain null, not zero."""
    if not isinstance(cpu_sample_seconds, (int, float)) or not 0.05 <= cpu_sample_seconds <= 2:
        raise ValueError("CPU sampling interval must be between 0.05 and 2 seconds.")
    started = datetime.now(timezone.utc).isoformat()
    start = time.monotonic()
    if WINDOWS:
        total, available = windows_memory()
        memory = {"total_bytes": total, "available_bytes": available,
                  "used_bytes": total - available if total is not None else None,
                  "swap_total_bytes": None, "swap_used_bytes": None}
        return {"started_at": started, "finished_at": datetime.now(timezone.utc).isoformat(),
                "collection_seconds": round(time.monotonic() - start, 3),
                "cpu": {"utilization_percent": None}, "memory": memory, "gpus": []}
    first = _cpu_counters(proc_root)
    time.sleep(cpu_sample_seconds)
    cpu = _cpu_percent(first, _cpu_counters(proc_root))
    memory = _memory(proc_root)
    devices = _discover_gpus(sys_root=sys_root)
    nvidia, nvidia_error = ({}, None)
    if any(gpu.vendor == "NVIDIA" and gpu.driver == "nvidia" for gpu in devices):
        nvidia, nvidia_error = _nvidia_metrics(shutil.which("nvidia-smi"))
    gpus = []
    for gpu in devices:
        metrics = dict.fromkeys(_GPU_FIELDS)
        source, power_source, error = None, None, None
        if gpu.vendor == "AMD" and gpu.driver == "amdgpu":
            source = "amdgpu sysfs/hwmon"
            readings, power_source = _amd_metrics(sys_root / "bus/pci/devices" / gpu.pci_address)
            metrics.update(readings)
        elif gpu.vendor == "NVIDIA" and gpu.driver == "nvidia":
            source = "nvidia-smi"
            metrics.update(nvidia.get(gpu.pci_address, {}))
            error = nvidia_error or (None if gpu.pci_address in nvidia else "No matching PCI telemetry.")
            if metrics["power_w"] is not None:
                power_source = "power.draw"
        else:
            error = "No supported telemetry provider for this driver."
        total, used = metrics["vram_total_bytes"], metrics["vram_used_bytes"]
        if total is not None and (total == 0 or (used is not None and used > total)):
            metrics["vram_used_bytes"] = None
        missing = [key for key in _GPU_FIELDS if metrics[key] is None]
        gpus.append({"pci_address": gpu.pci_address, "vendor": gpu.vendor, "driver": gpu.driver,
                     "source": source, "power_source": power_source, **metrics,
                     "status": "unavailable" if len(missing) == len(_GPU_FIELDS) else
                               "partial" if missing else "available",
                     "missing_metrics": missing, "error": error})
    return {"started_at": started, "finished_at": datetime.now(timezone.utc).isoformat(),
            "collection_seconds": round(time.monotonic() - start, 3),
            "cpu": {"utilization_percent": cpu}, "memory": memory, "gpus": gpus}
