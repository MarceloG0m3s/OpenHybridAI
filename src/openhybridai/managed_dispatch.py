"""Experimental explicit managed inference under guarded API admission.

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
    def __init__(self, config, paths, guard, store, *, admission=None):
        self.config = config
        self.paths = paths
        self.guard = guard
        self.store = store
        self.uncertain = threading.Event()
        self.failed_manager = None
        self.admission = admission
        self._transition = threading.Lock()
        self._ready = None
        self.idle_seconds = config["managed_execution"].get("resident_idle_seconds", 0)
        self._resident = None
        self._stop = threading.Event()
        self._worker = None

    def start(self):
        if self.idle_seconds:
            self._worker = threading.Thread(target=self._monitor,
                                            name="ohai-residency", daemon=True)
            self._worker.start()

    def close(self):
        self._stop.set()
        if self._worker is not None:
            self._worker.join()
        self.maintain(force=True)

    def _journal(self, kind, status, details):
        # Cleanup must not depend on successful persistent audit writes.
        try:
            self.store.record_event(kind, status, details=details)
        except Exception:
            pass

    def _stop_manager(self, manager):
        """Called under transition lock, before releasing physical admission."""
        self._ready = None
        try:
            if manager.state == "cleanup_failed":
                raise RuntimeAdapterError("Managed cleanup incomplete.")
            manager.stop()
            if manager.state != "stopped" or manager.container_name is not None:
                raise RuntimeAdapterError("Managed cleanup incomplete.")
            self.require_clear()
        except BaseException as exc:
            self.failed_manager = manager
            self.uncertain.set()
            if self.admission is not None:
                self.admission.mark_uncertain()
            raise RuntimeAdapterError("Managed cleanup unconfirmed; execution blocked.") from exc

    def finish_request(self, name, *, keep):
        """API finally path: park or clean before releasing the request slot."""
        with self._transition:
            try:
                if self._resident is not None and self._resident[0] == name:
                    _, manager, deadline = self._resident
                    if (keep and not self._stop.is_set() and time.monotonic() < deadline
                            and self.admission.park(name)):
                        self._journal("managed_residency", "retained", {
                            "runtime": name, "idle_seconds": self.idle_seconds})
                        return None
                    self._resident = None
                    try:
                        self._stop_manager(manager)
                    except RuntimeAdapterError:
                        self._journal("managed_residency", "cleanup_failed", {"runtime": name})
            except BaseException:
                self.admission.mark_uncertain()
                raise
            return self.admission.release(name)

    def maintain(self, *, force=False):
        """Expire or evict only idle, owned containers, never running inference."""
        with self._transition:
            if self._resident is None:
                return
            name, manager, deadline = self._resident
            idle, waiting, uncertain = self.admission.idle_status(name)
            if not idle:
                return
            reason = ("shutdown" if force else "execution_uncertain" if uncertain
                      else "expired" if time.monotonic() >= deadline
                      else "waiting_work" if waiting else None)
            if reason is None:
                try:
                    self.paths.require_ready()
                    reasons, _ = self.guard.check(name, "background")
                    if reasons:
                        reason = "resource_pressure"
                except Exception:
                    reason = "telemetry_unavailable"
            if reason is None or not self.admission.claim_idle(name):
                return
            self._resident = None
            try:
                self._stop_manager(manager)
                self._journal("managed_residency", "evicted", {
                    "runtime": name, "reason": reason})
            except RuntimeAdapterError:
                self._journal("managed_residency", "cleanup_failed", {
                    "runtime": name, "reason": reason})
            finally:
                released = self.admission.release(name)
                if released is not None:
                    self._journal("resource_reservation", "released", released)

    def _monitor(self):
        while not self._stop.wait(1):
            try:
                self.maintain()
            except Exception:
                self.admission.mark_uncertain()
                self._journal("managed_residency", "monitor_failed", {})
                self.maintain(force=True)
                return

    def require_clear(self, expected=None):
        if self.uncertain.is_set():
            raise DispatchRefused(["execution_state_uncertain"])
        names = _command("podman", "--remote=false", "ps", "-a",
                         "--filter", "label=io.openhybridai.lifecycle",
                         "--format", "{{.Names}}").splitlines()
        if names != ([] if expected is None else [expected]):
            raise DispatchRefused(["managed_container_conflict"])

    def require_ollama_clear(self, name, *, authorize=None):
        """Check inventory and commit under the same lifecycle transition lock.

        This is logical authorization, not atomic network transmission.
        The callback must not re-enter this transition lock.
        """
        if self.admission is None:
            self.require_clear()
            return authorize() if authorize is not None else []
        if not self._transition.acquire(blocking=False):
            raise DispatchRefused(["managed_transition_active"])
        try:
            expected = None
            if self._ready is not None:
                managed_name, expected = self._ready
                if (self.config["routing"]["gpu_pci_addresses"].get(name)
                        == self.config["managed_runtimes"][managed_name]["gpu_pci_address"]):
                    raise DispatchRefused(["managed_gpu_conflict"])
            self.require_clear(expected)
            return authorize() if authorize is not None else []
        finally:
            self._transition.release()

    def _ollama_empty(self, name):
        # Sequential mode retains the all-endpoint empty requirement. In mixed
        # mode only the same mapped GPU must be empty; all inventories must
        # still be complete. Operator must verify actual Ollama placement.
        target = self.config["managed_runtimes"][name]["gpu_pci_address"]
        for runtime, settings in self.config["runtimes"].items():
            try:
                report = create_runtime(**settings).residency()
            except (RuntimeAdapterError, ValueError) as exc:
                raise DispatchRefused(["ollama_residency_unknown"]) from exc
            if report.get("state") != "available" or report.get("omitted_model_count") != 0:
                raise DispatchRefused(["ollama_residency_not_empty"])
            if self.admission is not None and self.config["routing"]["gpu_pci_addresses"][runtime] != target:
                continue
            if (report.get("reported_model_count") != 0
                    or report.get("models") != []
                    or report.get("total_reported_vram_bytes") != 0):
                raise DispatchRefused(["ollama_residency_not_empty"])

    def _authorize(self, name, priority, phase, expected):
        self.paths.require_ready()
        self.require_clear(expected)
        verify_device(self.config["managed_runtimes"][name])
        self._ollama_empty(name)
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
        if self.admission is None:
            reasons = self.guard.commit_decision(observed_at, epoch)
        elif phase == "startup" and expected is None:
            reasons = self.guard.decision_reasons(observed_at, epoch)
            if reasons:
                raise DispatchRefused(reasons)
            reasons, reservation = self.admission.reserve(
                name, name, audit.get("fresh_metrics", {}), observed_at=observed_at)
            self.store.record_event("resource_reservation", "declined" if reasons else "reserved",
                                    details={**reservation, "priority": priority})
        else:
            authorize = (lambda: self.admission.authorize_startup(
                name, audit.get("fresh_metrics", {}), observed_at)) if phase == "startup" else (
                lambda: self.admission.authorize_dispatch(name, observed_at))
            reasons = self.guard.commit_decision(observed_at, epoch, authorize)
        if reasons:
            raise DispatchRefused(reasons)

    def run(self, name, model, prompt, priority, *, include_metrics=False):
        """Called with exclusive GPU admission and at most one managed lane."""
        settings = self.config["managed_runtimes"][name]
        if model != settings["model_alias"] or not isinstance(prompt, str) or not prompt.strip():
            raise ValueError("Invalid managed model or prompt.")
        if len(prompt.encode("utf-8")) > 1024 * 1024:
            raise ValueError("Prompt exceeds the size limit.")
        root = os.environ.get("XDG_RUNTIME_DIR")
        if not root:
            raise DispatchRefused(["managed_runtime_directory_unavailable"])
        manager = None
        reused = False
        retained = False
        started = time.monotonic()
        try:
            with self._transition:
                if self._resident is not None:
                    resident_name, manager, deadline = self._resident
                    if resident_name != name:
                        manager = None
                        raise DispatchRefused(["managed_gpu_conflict"])
                    self._resident = None
                    if time.monotonic() >= deadline:
                        raise DispatchRefused(["managed_residency_expired"])
                    reused = True
                else:
                    self._authorize(name, priority, "startup", None)
                    manager = create_managed_runtime(self.config, name, self.paths, runtime_dir=root)
                    started = time.monotonic()
                    manager.start(before_start=lambda: self._authorize(
                        name, priority, "startup", manager.container_name))
                    self._ready = (name, manager.container_name)
            ready = time.monotonic()
            answer = manager.generate(prompt, before_send=lambda: self._authorize(
                name, priority, "generation", manager.container_name))
            generated = time.monotonic()
            metrics = getattr(manager, "last_metrics", None)
            if self.idle_seconds:
                with self._transition:
                    self._resident = (name, manager, generated + self.idle_seconds)
                    retained = True
                    if reused:
                        self._journal("managed_residency", "reused", {"runtime": name})
        finally:
            if manager is not None and not retained:
                with self._transition:
                    self._stop_manager(manager)
        if include_metrics:
            return answer, {"backend": metrics,
                            "managed_startup_ms": 0 if reused else (ready - started) * 1000,
                            "managed_generation_ms": (generated - ready) * 1000,
                            "managed_cleanup_ms": None if retained else (time.monotonic() - generated) * 1000,
                            **({"managed_reused": reused} if self.idle_seconds else {})}
        return answer
