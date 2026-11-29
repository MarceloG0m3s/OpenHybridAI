"""Opt-in periodic observation and temporal hysteresis for API admission."""

import threading
import time

from .desktop_guard import evaluate_guard, _valid

_COLLECTION_TIMEOUT = 4.0
_CLOSE_TIMEOUT = 5.0
FRESH_MAX_AGE_SECONDS = 5.0


def fresh_observation(started, now):
    return _valid(started) and _valid(now) and 0 <= now - started <= FRESH_MAX_AGE_SECONDS


def _metrics(config, runtime, snapshot):
    """Copy only finite, bounded numeric readings used by guard policy."""
    snapshot = snapshot if isinstance(snapshot, dict) else {}
    def numbers(data, fields):
        data = data if isinstance(data, dict) else {}
        return {key: data[key] if _valid(data.get(key), 0, limit) else None
                for key, limit in fields.items()}

    memory = numbers(snapshot.get("memory"), {
        key: 2**63 - 1 for key in ("total_bytes", "available_bytes",
                                  "swap_total_bytes", "swap_used_bytes")})
    cpu = numbers(snapshot.get("cpu"), {"utilization_percent": 100})
    gpus = snapshot.get("gpus")
    by_pci = {g["pci_address"]: g for g in gpus
              if isinstance(g, dict) and isinstance(g.get("pci_address"), str)} if isinstance(gpus, list) else {}
    fields = {"utilization_percent": 100, "vram_total_bytes": 2**63 - 1,
              "vram_used_bytes": 2**63 - 1, "temperature_c": 150,
              "hotspot_c": 150, "memory_temperature_c": 150}
    def gpu(address):
        raw = by_pci.get(address, {})
        status = raw.get("status")
        return {**numbers(raw, fields), "status": status if status in
                ("available", "partial", "unavailable") else "unknown"}
    target = config["routing"]["gpu_pci_addresses"].get(runtime)
    desktop = config["desktop_guard"]["desktop_gpu_pci_address"]
    return {"memory": memory, "cpu": cpu, "target_gpu": gpu(target),
            "desktop_gpu": gpu(desktop)}


class AdaptiveResourceManager:
    """Per-server, bounded state. Periodic samples alone credit recovery.

    A fresh check is always required. No active work is stopped, and no
    deferred request is retained or retried. The collector is read-only.
    """

    def __init__(self, config, collector, clock=time.monotonic):
        self.config = config
        self.settings = config["desktop_guard"]
        self.collector = collector
        self.clock = clock
        self.enabled = self.settings["adaptive_enabled"]
        self.interval = self.settings["sample_interval_seconds"]
        self._lock = threading.Lock()
        self._stop = threading.Event()
        self._thread = None
        self._last_sample = None
        self._epoch = 0
        self._inflight = None
        self._lifecycle_lock = threading.Lock()
        self._states = {name: {"healthy_samples": 0, "reasons": [],
                              "periodic_metrics": None}
                        for name in config["runtimes"]}

    def _read(self):
        # At most one collector call in flight, even after a timeout. Discard
        # late results. A stuck daemon cannot be killed safely by Python.
        if self._stop.is_set() or (self._inflight is not None and not self._inflight.is_set()):
            return None
        done = threading.Event()
        result = []
        def collect():
            try:
                result.append(self.collector())
            except Exception:
                pass
            finally:
                done.set()
        worker = threading.Thread(target=collect, name="openhybridai-telemetry-read", daemon=True)
        self._inflight = done
        try:
            worker.start()
        except Exception:
            done.set()
            return None
        if not done.wait(_COLLECTION_TIMEOUT) or self._stop.is_set():
            return None
        return result[0] if result and isinstance(result[0], dict) else None

    def _invalidate(self):
        # Called with state lock held; no stale credit escapes a failed read.
        self._last_sample = None
        self._epoch += 1
        for state in self._states.values():
            state.update(healthy_samples=0, reasons=["telemetry_unavailable"],
                         periodic_metrics=None)

    def decision_reasons(self, started, epoch):
        return self.commit_decision(started, epoch)

    def commit_decision(self, started, epoch, authorize=None):
        """Check failure epoch and age while committing optional admission.

        Lock order is manager then admission; the callback must not collect,
        access storage or call the manager again.
        """
        with self._lock:
            if self._stop.is_set() or epoch != self._epoch:
                return ["telemetry_unavailable"]
            if not fresh_observation(started, self.clock()):
                return ["fresh_telemetry_expired"]
            return authorize() if authorize is not None else []

    def _observe(self, snapshot, periodic):
        for name, state in self._states.items():
            reasons = evaluate_guard(self.config, name, "background", snapshot)
            if reasons:
                state["healthy_samples"] = 0
                state["reasons"] = reasons
            elif periodic:
                state["healthy_samples"] = min(
                    state["healthy_samples"] + 1,
                    self.settings["opportunistic_recovery_samples"])
                state["reasons"] = []
            if periodic:
                state["periodic_metrics"] = _metrics(self.config, name, snapshot)

    def sample_once(self):
        if not self.enabled:
            return
        with self._lock:
            try:
                started = self.clock()
                snapshot = self._read()
                if snapshot is None or not fresh_observation(started, self.clock()):
                    self._invalidate()
                    return
                if self._stale():
                    for state in self._states.values():
                        state["healthy_samples"] = 0
                self._observe(snapshot, periodic=True)
                self._last_sample = started
            except Exception:
                self._invalidate()

    def _loop(self):
        while not self._stop.is_set():
            self.sample_once()
            if self._stop.wait(self.interval):
                break

    def start(self):
        with self._lifecycle_lock:
            if self.enabled and self._thread is None and not self._stop.is_set():
                thread = threading.Thread(target=self._loop,
                                          name="openhybridai-resource-monitor", daemon=True)
                thread.start()
                self._thread = thread

    def close(self):
        with self._lifecycle_lock:
            self._stop.set()
            thread = self._thread
        if thread is not None:
            thread.join(timeout=_CLOSE_TIMEOUT)
        return thread is None or not thread.is_alive()

    def _age(self):
        return None if self._last_sample is None else max(0, self.clock() - self._last_sample)

    def _stale(self):
        age = self._age()
        return self._stop.is_set() or age is None or age > 2 * self.interval + 4

    def check(self, runtime, priority):
        """Fresh guard decision plus bounded telemetry audit."""
        with self._lock:
            started = self.clock()
            snapshot = None
            try:
                snapshot = self._read()
                if snapshot is None or not fresh_observation(started, self.clock()):
                    raise ValueError("Unavailable or expired telemetry.")
                reasons = evaluate_guard(self.config, runtime, priority, snapshot)
                # Fresh pressure invalidates recovery even for other mapped runtimes.
                self._observe(snapshot, periodic=False)
                fresh = _metrics(self.config, runtime, snapshot)
            except Exception:
                self._invalidate()
                reasons = ["telemetry_unavailable"]
                fresh = _metrics(self.config, runtime, None)
            state = self._states[runtime]
            if priority != "foreground" and not reasons:
                required = self.settings[priority + "_recovery_samples"]
                if self._stale():
                    reasons = ["adaptive_telemetry_stale"]
                elif state["healthy_samples"] < required:
                    reasons = ["adaptive_recovery_pending"]
            audit = {"fresh_metrics": fresh,
                     "fresh_age_seconds": max(0, self.clock() - started),
                     "fresh_started_monotonic": started,
                     "observation_epoch": self._epoch,
                     "periodic_metrics": state["periodic_metrics"],
                     "periodic_age_seconds": self._age(),
                     "healthy_samples": state["healthy_samples"],
                     "last_pressure_reasons": list(state["reasons"]),
                     "limits": {key: value for key, value in self.settings.items()
                                if type(value) is int}}
            return reasons, audit

    def status(self):
        with self._lock:
            return {"enabled": self.enabled, "sample_interval_seconds": self.interval,
                    "periodic_age_seconds": self._age(), "stale": self._stale() if self.enabled else None,
                    "background_recovery_samples": self.settings["background_recovery_samples"],
                    "opportunistic_recovery_samples": self.settings["opportunistic_recovery_samples"],
                    "runtimes": {name: {"healthy_samples": state["healthy_samples"],
                                        "last_pressure_reasons": list(state["reasons"])}
                                 for name, state in self._states.items()} if self.enabled else {}}
