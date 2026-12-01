"""Experimental explicit managed inference under the API's sequential admission.

This is an advisory, trusted single-process boundary, not a GPU lease or a
cross-process lock. External clients must not submit work to the backends.
"""

import os
import subprocess
import threading
import time
from pathlib import Path

from .config import create_managed_runtime
from .desktop_guard import _valid
from .resources import _pci_address
from .runtime import create_runtime
from .runtime_contract import DispatchRefused, RuntimeAdapterError

_MIB = 1024 * 1024


def _command(*args):
    try:
        return subprocess.run(args, capture_output=True, text=True, check=True,
                              timeout=5).stdout
    except (OSError, subprocess.SubprocessError, UnicodeError) as exc:
        raise DispatchRefused(["managed_identity_or_inventory_unavailable"]) from exc


def verify_device(settings):
    """Bind declared PCI to the expected local vendor, driver and CUDA UUID."""
    address = settings["gpu_pci_address"]
    backend = settings["backend"]
    root = Path("/sys/bus/pci/devices") / address
    try:
        vendor = (root / "vendor").read_text(encoding="ascii").strip()
        driver = (root / "driver").resolve(strict=True).name
    except (OSError, UnicodeError) as exc:
        raise DispatchRefused(["managed_device_unavailable"]) from exc
    if backend == "vulkan":
        if vendor != "0x1002" or driver != "amdgpu" or settings["device"] != address:
            raise DispatchRefused(["managed_device_mismatch"])
        return
    if backend != "cuda" or vendor != "0x10de" or driver != "nvidia":
        raise DispatchRefused(["managed_device_mismatch"])
    rows = _command("nvidia-smi", "--query-gpu=uuid,pci.bus_id",
                    "--format=csv,noheader,nounits").splitlines()
    devices = {}
    for row in rows:
        fields = [field.strip() for field in row.split(",")]
        if len(fields) != 2 or not fields[0].startswith("GPU-"):
            raise DispatchRefused(["managed_device_inventory_invalid"])
        uuid, pci = fields[0].lower(), _pci_address(fields[1])
        if pci is None or uuid in devices or pci in devices.values():
            raise DispatchRefused(["managed_device_inventory_invalid"])
        devices[uuid] = pci
    if devices.get(settings["device"].lower()) != address:
        raise DispatchRefused(["managed_device_mismatch"])


def guard_configuration(config):
    """Extend only the guard's view, not the Ollama routing registry."""
    return {**config,
            "runtimes": {**config["runtimes"], **config["managed_runtimes"]},
            "routing": {"gpu_pci_addresses": {
                **config["routing"]["gpu_pci_addresses"],
                **{name: settings["gpu_pci_address"]
                   for name, settings in config["managed_runtimes"].items()}}}}


class ManagedDispatch:
    def __init__(self, config, paths, guard, store):
        self.config = config
        self.paths = paths
        self.guard = guard
        self.store = store
        self.uncertain = threading.Event()
        self.failed_manager = None

    def require_clear(self, expected=None):
        if self.uncertain.is_set():
            raise DispatchRefused(["execution_state_uncertain"])
        names = _command("podman", "--remote=false", "ps", "-a",
                         "--filter", "label=io.openhybridai.lifecycle",
                         "--format", "{{.Names}}").splitlines()
        if names != ([] if expected is None else [expected]):
            raise DispatchRefused(["managed_container_conflict"])

    def _ollama_empty(self):
        # Conservative: require all configured Ollama inventories empty,
        # even when a configured endpoint is mapped to another GPU.
        for settings in self.config["runtimes"].values():
            try:
                report = create_runtime(**settings).residency()
            except (RuntimeAdapterError, ValueError) as exc:
                raise DispatchRefused(["ollama_residency_unknown"]) from exc
            if (report.get("state") != "available"
                    or report.get("reported_model_count") != 0
                    or report.get("omitted_model_count") != 0
                    or report.get("models") != []
                    or report.get("total_reported_vram_bytes") != 0):
                raise DispatchRefused(["ollama_residency_not_empty"])

    def _authorize(self, name, priority, phase, expected):
        self.paths.require_ready()
        self.require_clear(expected)
        verify_device(self.config["managed_runtimes"][name])
        self._ollama_empty()
        reasons, audit = self.guard.check(name, priority)
        observed_at = audit.pop("fresh_started_monotonic", None)
        epoch = audit.pop("observation_epoch", None)
        if phase == "startup" and not reasons:
            budget = self.config["managed_execution"]["startup_budgets"][name]
            settings = self.config["desktop_guard"]
            fresh = audit.get("fresh_metrics", {})
            memory, gpu = fresh.get("memory", {}), fresh.get("target_gpu", {})
            total, available = memory.get("total_bytes"), memory.get("available_bytes")
            vram, used = gpu.get("vram_total_bytes"), gpu.get("vram_used_bytes")
            if (not _valid(total, 1) or not _valid(available, 0, total)
                    or available < (settings["min_available_ram_mib"] + budget["ram_mib"]) * _MIB):
                reasons.append("managed_startup_ram_low_or_unknown")
            if (not _valid(vram, 1) or not _valid(used, 0, vram)
                    or vram - used < (settings["min_free_vram_mib"] + budget["vram_mib"]) * _MIB):
                reasons.append("managed_startup_vram_low_or_unknown")
            if (not _valid(gpu.get("utilization_percent"), 0, 100)
                    or gpu["utilization_percent"] > 20):
                reasons.append("managed_startup_gpu_busy_or_unknown")
        self.store.record_event("managed_guard", "deferred" if reasons else "allowed",
                                details={"runtime": name, "priority": priority,
                                         "phase": phase, "reasons": reasons, **audit})
        if reasons:
            raise DispatchRefused(reasons)
        self.paths.require_ready()
        reasons = self.guard.commit_decision(observed_at, epoch)
        if reasons:
            raise DispatchRefused(reasons)

    def run(self, name, model, prompt, priority, *, include_metrics=False):
        """Called only while holding the API's exclusive sequential slot."""
        settings = self.config["managed_runtimes"][name]
        if model != settings["model_alias"] or not isinstance(prompt, str) or not prompt.strip():
            raise ValueError("Invalid managed model or prompt.")
        if len(prompt.encode("utf-8")) > 1024 * 1024:
            raise ValueError("Prompt exceeds the size limit.")
        root = os.environ.get("XDG_RUNTIME_DIR")
        if not root:
            raise DispatchRefused(["managed_runtime_directory_unavailable"])
        # Early check before creating anything, then fresh checks at the
        # actual startup and generation callbacks.
        self._authorize(name, priority, "startup", None)
        manager = create_managed_runtime(self.config, name, self.paths, runtime_dir=root)
        started = time.monotonic()
        try:
            manager.start(before_start=lambda: self._authorize(
                name, priority, "startup", manager.container_name))
            ready = time.monotonic()
            answer = manager.generate(prompt, before_send=lambda: self._authorize(
                name, priority, "generation", manager.container_name))
            generated = time.monotonic()
            metrics = getattr(manager, "last_metrics", None)
        finally:
            try:
                # Do not retry an incomplete cleanup automatically.
                if manager.state == "cleanup_failed":
                    raise RuntimeAdapterError("Managed cleanup incomplete.")
                manager.stop()
                if manager.state != "stopped" or manager.container_name is not None:
                    raise RuntimeAdapterError("Managed cleanup incomplete.")
                self.require_clear()
            except BaseException as exc:
                self.failed_manager = manager
                self.uncertain.set()
                raise RuntimeAdapterError("Managed cleanup unconfirmed; execution blocked.") from exc
        if include_metrics:
            return answer, {"backend": metrics, "managed_startup_ms": (ready - started) * 1000,
                            "managed_generation_ms": (generated - ready) * 1000,
                            "managed_cleanup_ms": (time.monotonic() - generated) * 1000}
        return answer
