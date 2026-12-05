"""Opt-in four-runtime routing. Ranking is advisory; admission stays authoritative."""

import math
import threading
import time
from collections import OrderedDict, deque
from datetime import datetime, timezone
from statistics import median

from .config import probe_runtimes
from .desktop_guard import evaluate_guard, unique_gpu_readings, _valid
from .managed_dispatch import guard_configuration, verify_device
from .resources import collect_resources
from .router import RoutingError, _resident_hint
from .runtime import create_runtime, local_model_name
from .runtime_contract import RuntimeAdapterError, DispatchRefused

_MIB = 1024 * 1024
_TTL = 900


class PerformanceHistory:
    """Bounded process-local successful observations, no text or persistence."""

    def __init__(self, clock=time.monotonic):
        self._clock = clock
        self._lock = threading.Lock()
        self._rates = OrderedDict()
        self._managed = set()

    def record(self, name, model, identity, metrics, *, managed=False):
        if not isinstance(identity, str) or not identity or not local_model_name(model):
            return
        with self._lock:
            if managed:
                self._managed.add((name, model))
            if not isinstance(metrics, dict):
                return
            expected = "llama.cpp" if managed else "ollama"
            count = metrics.get("generated_tokens")
            rate = metrics.get("generated_tokens_per_second")
            if (metrics.get("source") != expected or type(count) is not int
                    or count < 16 or not _valid(rate, 0.001, 1e6)):
                return
            key = (name, model, identity)
            samples = self._rates.pop(key, deque(maxlen=5))
            samples.append((self._clock(), float(rate)))
            self._rates[key] = samples
            if len(self._rates) > 128:
                self._rates.popitem(last=False)

    def managed_validated(self, name, model):
        with self._lock:
            return (name, model) in self._managed

    def rate(self, name, model, identity):
        with self._lock:
            now = self._clock()
            rates = [rate for at, rate in self._rates.get((name, model, identity), ())
                     if 0 <= now - at <= _TTL]
            return median(rates) if len(rates) >= 2 else None


def _complete_empty(report):
    return (isinstance(report, dict) and report.get("state") == "available"
            and report.get("omitted_model_count") == 0
            and report.get("reported_model_count") == 0
            and report.get("models") == []
            and report.get("total_reported_vram_bytes") == 0)


def choose_intelligent(config, model, statuses, snapshot, validated, reports,
                       history, admission_snapshot, priority, *, managed_available=(),
                       now=None, allow_managed=True):
    """Rank eligible candidates; do not reserve or send inference here."""
    if not local_model_name(model):
        raise ValueError("An explicit local model name:tag is required.")
    guard = config["desktop_guard"]
    if not (guard["enabled"] and guard["adaptive_enabled"]
            and config["concurrency"]["enabled"]):
        raise RoutingError("Intelligent routing requires parallel admission and adaptive Desktop Guard.")
    if admission_snapshot.get("execution_state_uncertain"):
        raise RoutingError("Execution state uncertain.")
    now = now if now is not None else datetime.now(timezone.utc)
    mixed = config.get("managed_execution", {}).get("mixed_concurrency", False)
    view = guard_configuration(config) if mixed else config
    mapping = view["routing"]["gpu_pci_addresses"]
    if not isinstance(snapshot, dict):
        raise RoutingError("Telemetry unavailable.")
    gpus = unique_gpu_readings(snapshot.get("gpus"))
    memory = snapshot.get("memory")
    available = memory.get("available_bytes") if isinstance(memory, dict) else None
    idle = set(admission_snapshot.get("resident_runtimes", []))
    candidates = []
    rejected = {}

    for name, pci in mapping.items():
        managed = name not in config["runtimes"]
        status = statuses.get(name, {})
        resident = False
        identity = name if managed else status.get("validation_key")
        reason = None
        if managed:
            settings = config["managed_runtimes"][name]
            if not allow_managed or not mixed or settings["model_alias"] != model:
                reason = "managed_not_authorized"
            elif name not in managed_available or not history.managed_validated(name, model):
                reason = "managed_not_validated"
            elif any(not isinstance(reports.get(other), dict)
                     or reports[other].get("state") != "available"
                     or reports[other].get("omitted_model_count") != 0
                     or (other_pci == pci and not _complete_empty(reports[other]))
                     for other, other_pci in config["routing"]["gpu_pci_addresses"].items()):
                reason = "ollama_inventory_conflict"
            resident = name in idle
            budget = config["managed_execution"]["startup_budgets"].get(name)
        else:
            if (model not in config["runtimes"][name]["allowed_models"]
                    or status.get("state") != "available"
                    or model not in status.get("authorized_models", [])
                    or not isinstance(identity, str) or identity not in validated):
                reason = "ollama_not_validated"
            resident = _resident_hint(reports.get(name), model, now)
            budget = config["concurrency"]["runtime_budgets"].get(name)
        gpu = gpus.get(pci, {})
        util, total, used = (gpu.get(k) for k in (
            "utilization_percent", "vram_total_bytes", "vram_used_bytes"))
        if reason is None and (evaluate_guard(view, name, priority, snapshot)):
            reason = "guard_pressure"
        if reason is None and (gpu.get("status") not in ("available", "partial")
                or not _valid(util, 0, 100) or not _valid(total, 1)
                or not _valid(used, 0, total) or not _valid(available)
                or budget is None):
            reason = "telemetry_or_budget_unknown"
        if reason is None:
            # Existing owned managed reservation already accounts for its full
            # budget. All Ollama hints and new managed starts require full
            # additional headroom. Actual acquisition/startup rechecks this.
            additional = not (managed and resident)
            ram = guard["min_available_ram_mib"] + (budget["ram_mib"] if additional else 0)
            vram = guard["min_free_vram_mib"] + (budget["vram_mib"] if additional else 0)
            if available < ram * _MIB or total - used < vram * _MIB:
                reason = "insufficient_headroom"
            elif managed and additional and util > 20:
                reason = "managed_startup_gpu_busy"
        if reason:
            rejected[name] = reason
            continue
        candidates.append({
            "runtime": name, "engine": "llama.cpp" if managed else "ollama",
            "gpu_pci_address": pci, "utilization_percent": util,
            "free_vram_bytes": total - used, "resident": resident,
            "recent_decode_tps": history.rate(name, model, identity),
            "desktop_penalty": int(priority != "foreground"
                                   and pci == guard["desktop_gpu_pci_address"]),
            "pressure_band": int(util // 10),
        })
    if not candidates:
        raise RoutingError("No eligible intelligent routing candidate.")
    def tier(item):
        return (item["desktop_penalty"], item["pressure_band"], not item["resident"])
    best = min(tier(item) for item in candidates)
    finalists = [item for item in candidates if tier(item) == best]
    comparable = all(item["recent_decode_tps"] is not None for item in finalists)
    def rank(item):
        return (-(item["recent_decode_tps"] or 0) if comparable else 0,
                item["utilization_percent"], -item["free_vram_bytes"],
                item["runtime"] != config["default_runtime"], item["runtime"])
    winner = min(finalists, key=rank)
    return winner["runtime"], {
        "runtime": winner["runtime"], "priority": priority,
        "candidates": candidates, "excluded": rejected,
        "performance_used": comparable and len(finalists) > 1,
    }


def route_intelligent(config, model, validated, history, admission, priority, *,
                      allow_managed=True):
    """Read-only probes before admission; the selected runtime may later refuse."""
    statuses = probe_runtimes(config)
    reports = {}
    for name in config["routing"]["gpu_pci_addresses"]:
        try:
            reports[name] = create_runtime(**config["runtimes"][name]).residency()
        except (RuntimeAdapterError, ValueError):
            pass
    available = set()
    if allow_managed and config["managed_execution"]["mixed_concurrency"]:
        for name, settings in config["managed_runtimes"].items():
            if settings["model_alias"] != model or not history.managed_validated(name, model):
                continue
            try:
                verify_device(settings)
                available.add(name)
            except (DispatchRefused, RuntimeAdapterError, ValueError):
                pass
    return choose_intelligent(config, model, statuses, collect_resources(), validated,
                              reports, history, admission.snapshot(), priority,
                              managed_available=available, allow_managed=allow_managed)
