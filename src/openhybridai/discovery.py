"""Read-only workstation discovery."""

import os
import platform
import re
import shutil
import subprocess
from pathlib import Path

from .models import GPUInfo, SystemInfo

WINDOWS = os.name == "nt"


def windows_memory():
    """Return physical total and available bytes, or unknown on API failure."""
    import ctypes

    class MemoryStatus(ctypes.Structure):
        _fields_ = [("length", ctypes.c_uint32), ("load", ctypes.c_uint32),
                    ("total", ctypes.c_uint64), ("available", ctypes.c_uint64),
                    ("remaining", ctypes.c_uint64 * 5)]

    status = MemoryStatus()
    status.length = ctypes.sizeof(status)
    if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)):
        return status.total, status.available
    return None, None


_VENDOR_NAMES = {"0x1002": "AMD", "0x10de": "NVIDIA", "0x8086": "Intel"}


def _read_text(path: Path) -> str | None:
    try:
        return path.read_text(encoding="utf-8", errors="replace").strip()
    except OSError:
        return None


def _cpu_model() -> str:
    cpuinfo = _read_text(Path("/proc/cpuinfo"))
    if cpuinfo:
        for line in cpuinfo.splitlines():
            if line.lower().startswith(("model name", "hardware")) and ":" in line:
                return line.split(":", 1)[1].strip()
    return platform.processor() or "Unknown"


def _memory_total_bytes() -> int | None:
    meminfo = _read_text(Path("/proc/meminfo"))
    if meminfo:
        for line in meminfo.splitlines():
            if line.startswith("MemTotal:"):
                fields = line.split()
                if len(fields) >= 2 and fields[1].isdigit():
                    return int(fields[1]) * 1024
    try:
        return int(os.sysconf("SC_PAGE_SIZE")) * int(os.sysconf("SC_PHYS_PAGES"))
    except (ValueError, OSError, AttributeError):
        return None


def _lspci_descriptions(binary: str | None) -> dict[str, str]:
    if not binary:
        return {}
    pattern = re.compile(
        r"^([0-9a-fA-F:.]+)\s+.*?"
        r"(?:VGA compatible controller|3D controller|Display controller):\s*(.+)$"
    )
    try:
        result = subprocess.run(
            [binary, "-D", "-nn"], check=False, capture_output=True,
            text=True, timeout=3
        )
    except (OSError, subprocess.TimeoutExpired):
        return {}
    descriptions = {}
    for line in result.stdout.splitlines():
        match = pattern.match(line.strip())
        if match:
            descriptions[match.group(1).lower()] = match.group(2).strip()
    return descriptions


def _discover_gpus(
    sys_root: Path = Path("/sys"), lspci_binary: str | None = None
) -> list[GPUInfo]:
    """Discover PCI display controllers using sysfs; lspci only adds labels."""
    descriptions = _lspci_descriptions(lspci_binary)
    devices_dir = sys_root / "bus" / "pci" / "devices"
    discovered = []
    try:
        devices = sorted(devices_dir.iterdir())
    except OSError:
        return discovered

    for device_path in devices:
        vendor_id = _read_text(device_path / "vendor")
        class_id = _read_text(device_path / "class")
        device_id = _read_text(device_path / "device")
        if not vendor_id or not class_id or not class_id.lower().startswith("0x03"):
            continue
        vendor = _VENDOR_NAMES.get(vendor_id.lower(), f"PCI vendor {vendor_id}")
        try:
            driver = (device_path / "driver").resolve(strict=True).name
        except OSError:
            driver = None
        pci_address = device_path.name.lower()
        description = descriptions.get(
            pci_address, f"{vendor} GPU ({device_id or 'unknown device'})"
        )
        discovered.append(
            GPUInfo(vendor, pci_address, device_id or "unknown", driver, description)
        )
    return discovered


def discover_system() -> SystemInfo:
    """Return a read-only snapshot of the current workstation."""
    tool_names = ("ollama",) if WINDOWS else ("lspci", "nvidia-smi", "rocminfo", "rocm-smi", "ollama")
    tools = {name: shutil.which(name) for name in tool_names}
    return SystemInfo(
        operating_system=platform.system(),
        os_release=platform.release(),
        architecture=platform.machine(),
        cpu_model=(platform.processor() or "Unknown") if WINDOWS else _cpu_model(),
        logical_cores=os.cpu_count() or 1,
        memory_total_bytes=windows_memory()[0] if WINDOWS else _memory_total_bytes(),
        gpus=[] if WINDOWS else _discover_gpus(lspci_binary=tools["lspci"]),
        tools=tools,
    )
