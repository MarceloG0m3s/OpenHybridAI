"""Local desktop responsiveness validation via the loopback inference API."""

import argparse
import http.client
import json
import math
import re
import signal
import threading
import time
import webbrowser
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

from .desktop_probe import ProbeServer, ProbeState
from .runtime import local_model_name


_RUNTIME_NAME = re.compile(r"[a-z][a-z0-9_-]{0,31}")
_PROMPT = "Em cerca de 50 palavras, explique por que a responsividade do desktop importa durante inferência local. Responda em português."
_PHASES = ("baseline", "load", "recovery")
_MIN_FRAME_SAMPLES_PER_PHASE = 10
_BACKEND_METRICS = {
    "prompt_tokens", "generated_tokens", "prompt_tokens_per_second",
    "generated_tokens_per_second", "prompt_eval_ms", "generation_ms", "load_ms",
    "total_ms", "prompt_eval_count", "eval_count", "eval_duration", "load_duration",
}
_MANAGED_METRICS = {
    "managed_startup_ms", "managed_generation_ms", "managed_cleanup_ms", "managed_reused",
}
_MAX_API_BODY_BYTES = 2 * 1024 * 1024


class APIError(RuntimeError):
    """Sanitized API failure; response bodies are never retained."""

    def __init__(self, status, code="api_refused"):
        super().__init__(code)
        self.status = status
        self.code = code


def _finite_numbers(values, *, allow_zero=False):
    if not isinstance(values, (list, tuple)):
        return []
    minimum = 0 if allow_zero else 0.000001
    return [float(value) for value in values
            if type(value) in (int, float) and math.isfinite(value) and value >= minimum]


def percentile(values, percentile):
    """Return nearest-rank percentile, ignoring non-finite and nonnumeric values."""
    if (type(percentile) not in (int, float) or not math.isfinite(percentile)
            or not 0 <= percentile <= 100):
        raise ValueError("percentile must be between 0 and 100.")
    finite = sorted(_finite_numbers(values, allow_zero=True))
    if not finite:
        return None
    rank = max(1, math.ceil(float(percentile) * len(finite) / 100))
    return finite[rank - 1]


def summarize_phase(frames, event_delays, baseline_median_ms):
    """Summarize browser timings; long gaps are observations, not pass/fail."""
    intervals = _finite_numbers(frames)
    delays = _finite_numbers(event_delays, allow_zero=True)
    valid_baseline = (type(baseline_median_ms) in (int, float)
                      and math.isfinite(baseline_median_ms) and baseline_median_ms > 0)
    threshold = float(baseline_median_ms) * 1.5 if valid_baseline else None
    return {
        "frame_samples": len(intervals),
        "frame_interval_ms_p50": percentile(intervals, 50),
        "frame_interval_ms_p95": percentile(intervals, 95),
        "frame_interval_ms_p99": percentile(intervals, 99),
        "baseline_frame_interval_median_ms": (float(baseline_median_ms)
                                                if valid_baseline else None),
        "long_frame_gap_threshold_ms": threshold,
        "long_frame_gap_count": (sum(value > threshold for value in intervals)
                                  if threshold is not None else None),
        "event_samples": len(delays),
        "event_to_next_frame_ms_p50": percentile(delays, 50),
        "event_to_next_frame_ms_p95": percentile(delays, 95),
        "event_to_next_frame_ms_p99": percentile(delays, 99),
    }


def validate_options(runtime, model, api_port, output_path, baseline_seconds,
                     load_seconds, recovery_seconds, sample_interval_seconds,
                     confirm_exclusive, confirm_inference):
    if not isinstance(runtime, str) or not _RUNTIME_NAME.fullmatch(runtime):
        raise ValueError("Select one configured local runtime by name.")
    if not local_model_name(model):
        raise ValueError("Select an explicitly authorized local model alias.")
    if type(api_port) is not int or not 1 <= api_port <= 65535:
        raise ValueError("API port must be between 1 and 65535.")
    for value, label in ((baseline_seconds, "baseline"),
                         (load_seconds, "load"), (recovery_seconds, "recovery")):
        if type(value) is not int or not 10 <= value <= 300:
            raise ValueError(f"{label} duration must be between 10 and 300 seconds.")
    if (type(sample_interval_seconds) not in (int, float)
            or not math.isfinite(sample_interval_seconds)
            or not 2 <= sample_interval_seconds <= 10):
        raise ValueError("Sample interval must be between 2 and 10 seconds.")
    if confirm_exclusive is not True or confirm_inference is not True:
        raise ValueError("Explicit exclusive-session and local-inference confirmations are required.")
    path = Path(output_path).expanduser()
    if path.exists():
        raise FileExistsError("Report path already exists; choose a new path.")
    if not path.parent.exists() or not path.parent.is_dir():
        raise ValueError("Report directory must already exist.")
    return path


def check_desktop_guard(snapshot, runtime):
    if not isinstance(snapshot, dict) or snapshot.get("enabled") is not True:
        raise ValueError("Desktop Guard must be enabled for this test.")
    if snapshot.get("stale") is not False:
        raise ValueError("Desktop Guard telemetry must be fresh.")
    runtimes = snapshot.get("runtimes")
    health = runtimes.get(runtime) if isinstance(runtimes, dict) else None
    required = snapshot.get("background_recovery_samples")
    if (not isinstance(health, dict) or type(required) is not int or required < 1
            or type(health.get("healthy_samples")) is not int
            or health["healthy_samples"] < required
            or health.get("last_pressure_reasons") != []):
        raise ValueError("Selected runtime is not ready for guarded background work.")


def check_scheduler_state(snapshot):
    if not isinstance(snapshot, dict) or snapshot.get("execution_state_uncertain") is True:
        raise ValueError("Scheduler state is unavailable or uncertain.")
    for key in ("active", "pending"):
        if type(snapshot.get(key)) is not int or snapshot[key] < 0:
            raise ValueError("Scheduler state is incomplete.")
    if snapshot["active"] or snapshot["pending"]:
        raise ValueError("Wait for current scheduler work to finish before validation.")


def _check_periodic_scheduler(snapshot):
    if not isinstance(snapshot, dict):
        raise ValueError("api_telemetry_unavailable")
    if snapshot.get("execution_state_uncertain") is True:
        raise ValueError("scheduler_uncertain")
    active, pending = snapshot.get("active"), snapshot.get("pending")
    if type(active) is not int or active < 0 or type(pending) is not int or pending < 0:
        raise ValueError("api_telemetry_unavailable")
    if active > 1 or pending > 0:
        raise ValueError("scheduler_busy")


def _check_periodic_desktop_guard(snapshot, runtime):
    if not isinstance(snapshot, dict):
        raise ValueError("api_telemetry_unavailable")
    if snapshot.get("enabled") is not True:
        raise ValueError("desktop_guard_stale")
    if snapshot.get("stale") is not False:
        raise ValueError("desktop_guard_stale")
    required = snapshot.get("background_recovery_samples")
    runtimes = snapshot.get("runtimes")
    health = runtimes.get(runtime) if isinstance(runtimes, dict) else None
    if (type(required) is not int or required < 1 or not isinstance(health, dict)
            or type(health.get("healthy_samples")) is not int
            or not isinstance(health.get("last_pressure_reasons"), list)
            or any(not isinstance(reason, str) for reason in health["last_pressure_reasons"])):
        raise ValueError("api_telemetry_unavailable")
    if (health["healthy_samples"] < required or health["last_pressure_reasons"]):
        raise ValueError("desktop_guard_pressure")


def build_inference_payload(runtime, model):
    """Build the fixed, explicit, background-only inference request."""
    return {"provider": "local", "runtime": runtime, "model": model,
            "prompt": _PROMPT, "priority": "background", "include_metrics": True}


def _safe_metric_value(value):
    if type(value) is bool:
        return value
    if type(value) is int and 0 <= value <= 2**63 - 1:
        return value
    if type(value) is float and math.isfinite(value) and value >= 0:
        return value
    return None


def inference_record(body, elapsed_ms):
    """Extract approved metadata only; discard prompt and response text."""
    if (not isinstance(body, dict) or body.get("provider") != "local"
            or not isinstance(body.get("runtime"), str)
            or not isinstance(body.get("model"), str)
            or not isinstance(body.get("response"), str) or not body["response"].strip()):
        raise APIError(502, "invalid_inference_response")
    metrics = body.get("metrics") if isinstance(body.get("metrics"), dict) else {}
    backend = metrics.get("backend") if isinstance(metrics.get("backend"), dict) else None
    safe = {}
    if backend is not None:
        safe_backend = {key: cleaned for key, value in backend.items()
                        if key in _BACKEND_METRICS
                        and (cleaned := _safe_metric_value(value)) is not None}
        safe["backend"] = safe_backend or None
    for key in _MANAGED_METRICS:
        if key in metrics:
            cleaned = _safe_metric_value(metrics[key])
            if cleaned is not None:
                safe[key] = cleaned
    return {"runtime": body["runtime"], "model": body["model"],
            "request_ms": round(max(0, float(elapsed_ms)), 3), "metrics": safe}


def run_background_load(api, runtime, model, duration_seconds, *, cancel_event=None,
                        stop_check=None, clock=time.monotonic, sleep=time.sleep):
    """Run sequential inference; finish a started request but never start one late."""
    if type(duration_seconds) not in (int, float) or duration_seconds <= 0:
        raise ValueError("Load duration must be positive.")
    cancel_event = cancel_event or threading.Event()
    stop_check = stop_check or (lambda: False)
    started = clock()
    deadline = started + duration_seconds
    records, refusal_statuses = [], []
    cancelled = False
    stopped = False
    deadline_overrun = False
    future = None
    future_started = None
    with ThreadPoolExecutor(max_workers=1, thread_name_prefix="openhybridai-validation") as pool:
        while True:
            if cancel_event.is_set():
                cancelled = True
                stopped = True
            if stop_check():
                stopped = True
            if future is None:
                if stopped or clock() >= deadline:
                    break
                future_started = clock()
                future = pool.submit(api.infer, build_inference_payload(runtime, model))
            if future.done():
                try:
                    body = future.result()
                    records.append(inference_record(body, (clock() - future_started) * 1000))
                except APIError as exc:
                    refusal_statuses.append(exc.status)
                    stopped = True
                future = None
                future_started = None
                continue
            if clock() >= deadline:
                deadline_overrun = True
                stopped = True
            if cancel_event.is_set():
                cancelled = True
                stopped = True
            if stop_check():
                stopped = True
            sleep(0.02)

        if future is not None:
            deadline_overrun = deadline_overrun or clock() >= deadline
            # The loop never abandons an authorized inference already sent to the API.
            try:
                body = future.result()
                records.append(inference_record(body, (clock() - future_started) * 1000))
            except APIError as exc:
                refusal_statuses.append(exc.status)
    return {
        "success_count": len(records),
        "refusal_statuses": refusal_statuses,
        "records": records,
        "requested_duration_seconds": float(duration_seconds),
        "actual_duration_seconds": round(clock() - started, 3),
        "deadline_overrun": deadline_overrun,
        "cancelled": cancelled or cancel_event.is_set(),
        "stopped": stopped,
    }


class APIClient:
    """Small bounded HTTP client for the existing loopback-only API."""

    def __init__(self, port):
        self.port = port

    def request(self, route, payload=None, *, timeout=15):
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=timeout)
        headers = {"Host": f"127.0.0.1:{self.port}", "Connection": "close"}
        body = None
        if payload is not None:
            body = json.dumps(payload, separators=(",", ":")).encode("utf-8")
            headers["Content-Type"] = "application/json"
        try:
            conn.request("POST" if payload is not None else "GET", route, body, headers)
            with conn.getresponse() as response:
                raw = response.read(_MAX_API_BODY_BYTES + 1)
                if len(raw) > _MAX_API_BODY_BYTES:
                    raise APIError(502, "oversized_api_response")
                try:
                    result = json.loads(raw.decode("utf-8"))
                except (UnicodeDecodeError, json.JSONDecodeError):
                    raise APIError(502, "invalid_api_response") from None
                if response.status != 200:
                    raise APIError(response.status)
                if not isinstance(result, dict):
                    raise APIError(502, "invalid_api_response")
                return result
        except (OSError, http.client.HTTPException):
            raise APIError(None, "api_unavailable") from None
        finally:
            conn.close()

    def get(self, route):
        return self.request(route)

    def infer(self, payload):
        return self.request("/v1/inference", payload, timeout=900)


def _preflight(api, runtime, model):
    system = api.get("/v1/system")
    available = api.get("/v1/runtimes")
    runtimes = available.get("runtimes")
    managed = available.get("managed_runtimes")
    if isinstance(runtimes, dict) and runtime in runtimes:
        info = runtimes[runtime]
        if not isinstance(info, dict) or info.get("state") != "available":
            raise ValueError("Selected runtime is unavailable.")
        if model not in info.get("authorized_models", []):
            raise ValueError("Selected model is not currently authorized and available on this runtime.")
    elif isinstance(managed, dict) and runtime in managed:
        info = managed[runtime]
        if not isinstance(info, dict) or info.get("state") != "configured":
            raise ValueError("Selected managed runtime is unavailable.")
        if model not in info.get("allowed_models", []):
            raise ValueError("Selected model does not match the managed runtime authorization.")
    else:
        raise ValueError("Unknown configured runtime.")
    guard = api.get("/v1/desktop-guard")
    check_desktop_guard(guard, runtime)
    scheduler = api.get("/v1/scheduler")
    check_scheduler_state(scheduler)
    return system, guard, scheduler


def _system_metadata(system):
    if not isinstance(system, dict):
        return None
    fields = ("operating_system", "os_release", "architecture", "cpu_model",
              "logical_cores", "memory_total_bytes")
    result = {key: system[key] for key in fields if key in system}
    gpus = system.get("gpus")
    if isinstance(gpus, list):
        result["gpus"] = [{key: gpu.get(key) for key in
                           ("vendor", "pci_address", "device_id", "driver", "description")}
                          for gpu in gpus if isinstance(gpu, dict)]
    return result


def _resource_sample(snapshot):
    if not isinstance(snapshot, dict):
        raise APIError(502, "invalid_resource_snapshot")
    memory = snapshot.get("memory") if isinstance(snapshot.get("memory"), dict) else {}
    cpu = snapshot.get("cpu") if isinstance(snapshot.get("cpu"), dict) else {}
    result = {"cpu_utilization_percent": _safe_metric_value(cpu.get("utilization_percent")),
              "ram_available_bytes": _safe_metric_value(memory.get("available_bytes")),
              "gpus": []}
    gpus = snapshot.get("gpus")
    if isinstance(gpus, list):
        for gpu in gpus:
            if not isinstance(gpu, dict):
                continue
            row = {key: gpu.get(key) for key in ("pci_address", "vendor", "driver", "status")}
            for key in ("utilization_percent", "vram_total_bytes", "vram_used_bytes",
                        "temperature_c", "hotspot_c", "memory_temperature_c", "power_w"):
                row[key] = _safe_metric_value(gpu.get(key))
            result["gpus"].append(row)
    return result


def _summarize_resources(samples):
    if not samples:
        return {"samples": 0, "cpu_utilization_percent_max_observed": None,
                "ram_available_bytes_min_observed": None, "gpus": {}}
    cpu = [row["cpu_utilization_percent"] for row in samples
           if row.get("cpu_utilization_percent") is not None]
    ram = [row["ram_available_bytes"] for row in samples
           if row.get("ram_available_bytes") is not None]
    gpus = {}
    for sample in samples:
        for gpu in sample.get("gpus", []):
            address = gpu.get("pci_address")
            if not isinstance(address, str):
                continue
            target = gpus.setdefault(address, {"vendor": gpu.get("vendor"),
                                               "driver": gpu.get("driver"), "samples": 0})
            target["samples"] += 1
            for key in ("utilization_percent", "vram_used_bytes", "temperature_c",
                        "hotspot_c", "memory_temperature_c", "power_w"):
                value = gpu.get(key)
                if type(value) not in (int, float) or not math.isfinite(value):
                    continue
                summary_key = key + ("_min_observed" if key == "vram_used_bytes" else "_max_observed")
                old = target.get(summary_key)
                target[summary_key] = min(old, value) if key == "vram_used_bytes" and old is not None else (
                    max(old, value) if old is not None else value)
            available = gpu.get("vram_total_bytes")
            used = gpu.get("vram_used_bytes")
            if type(available) is int and type(used) is int and available >= used:
                free = available - used
                old = target.get("vram_free_bytes_min_observed")
                target["vram_free_bytes_min_observed"] = min(old, free) if old is not None else free
    return {
        "samples": len(samples),
        "cpu_utilization_percent_max_observed": max(cpu) if cpu else None,
        "ram_available_bytes_min_observed": min(ram) if ram else None,
        "gpus": gpus,
    }


def _guard_summary(samples):
    reasons = {}
    stale = 0
    for sample in samples:
        if sample.get("stale") is True:
            stale += 1
        for reason in sample.get("reasons", []):
            reasons[reason] = reasons.get(reason, 0) + 1
    return {"samples": len(samples), "stale_samples": stale,
            "pressure_reason_samples": reasons}


def _visual_evidence_stop_reason(snapshot):
    if not isinstance(snapshot, dict) or snapshot.get("display") is None:
        return "insufficient_visual_samples"
    if snapshot.get("rejected_batches", 0) > 0:
        return "probe_batch_rejected"
    phases = snapshot.get("phases")
    if not isinstance(phases, dict):
        return "insufficient_visual_samples"
    for phase in _PHASES:
        data = phases.get(phase)
        intervals = data.get("frame_intervals_ms") if isinstance(data, dict) else None
        if not isinstance(intervals, list) or len(_finite_numbers(intervals)) < _MIN_FRAME_SAMPLES_PER_PHASE:
            return "insufficient_visual_samples"
    return None


def _wait_for_browser(state, cancel_event, timeout_seconds=120):
    deadline = time.monotonic() + timeout_seconds
    while time.monotonic() < deadline:
        if cancel_event.is_set():
            return "cancelled"
        status = state.control_state()
        if status["connected"] and status["visible"]:
            return None
        time.sleep(0.25)
    return "probe_not_ready"


def _probe_stop_reason(state, cancel_event, telemetry_failure):
    if cancel_event.is_set():
        return "cancelled"
    if telemetry_failure:
        return telemetry_failure[0]
    status = state.control_state()
    if not status["connected"]:
        return "probe_disconnected"
    if not status["visible"]:
        return "probe_hidden"
    return None


def _wait_phase(duration, state, cancel_event, telemetry_failure):
    deadline = time.monotonic() + duration
    while time.monotonic() < deadline:
        reason = _probe_stop_reason(state, cancel_event, telemetry_failure)
        if reason:
            return reason
        time.sleep(0.25)
    return None


def _write_report(path, report):
    created = False
    try:
        with path.open("x", encoding="utf-8") as stream:
            created = True
            json.dump(report, stream, ensure_ascii=False, indent=2, allow_nan=False)
            stream.write("\n")
    except Exception:
        if created:
            try:
                path.unlink(missing_ok=True)
            except OSError:
                pass
        raise


def run_validation(runtime, model, api_port, output_path, baseline_seconds,
                   load_seconds, recovery_seconds, sample_interval_seconds, *,
                   confirm_exclusive, confirm_inference, cancel_event=None):
    output = validate_options(runtime, model, api_port, output_path,
                              baseline_seconds, load_seconds, recovery_seconds,
                              sample_interval_seconds, confirm_exclusive, confirm_inference)
    cancel_event = cancel_event or threading.Event()
    started = datetime.now(timezone.utc).isoformat()
    report = {
        "schema_version": 1,
        "status": "incomplete",
        "started_at": started,
        "finished_at": None,
        "runtime": runtime,
        "model": model,
        "phase_seconds_requested": {"baseline": baseline_seconds, "load": load_seconds,
                                     "recovery": recovery_seconds},
        "system": None,
        "display": None,
        "probe": {"rejected_batches": 0},
        "phases": {},
        "resources": {},
        "desktop_guard": {},
        "inference": {"success_count": 0, "refusal_statuses": [], "records": []},
        "stop_reason": None,
        "limitations": [
            "Browser frame/event timings are scheduling proxies, not physical input-to-photon latency.",
            "This result applies only to the recorded workstation and test conditions.",
            "Exclusivity outside this API process is an operator attestation.",
            "The collector stores no prompts or inference response text.",
        ],
    }
    api = APIClient(api_port)
    probe_state = ProbeState()
    probe = None
    telemetry_stop = threading.Event()
    telemetry_failure = []
    resource_samples = {phase: [] for phase in _PHASES}
    guard_samples = []
    sample_thread = None
    load_result = None
    try:
        system, _guard, _scheduler = _preflight(api, runtime, model)
        report["system"] = _system_metadata(system)
        probe = ProbeServer(probe_state).start()
        try:
            webbrowser.open(probe.url, new=1)
        except Exception:
            pass
        print("Mantenha a página do teste visível e pressione Espaço ou clique ocasionalmente.")
        print("Se uma inferência estiver em andamento ao cancelar, ela terminará pela API antes da saída.")
        print("Abra este endereço no navegador, se ele não abrir automaticamente: " + probe.url)
        reason = _wait_for_browser(probe_state, cancel_event)
        if reason:
            report["stop_reason"] = reason
            raise _StopValidation(reason)

        def sample_loop():
            while not telemetry_stop.is_set():
                phase = probe_state.control_state()["phase"]
                if phase in _PHASES:
                    try:
                        resource = _resource_sample(api.get("/v1/resources"))
                        guard = api.get("/v1/desktop-guard")
                        scheduler = api.get("/v1/scheduler")
                        _check_periodic_scheduler(scheduler)
                        _check_periodic_desktop_guard(guard, runtime)
                        health = guard["runtimes"][runtime]
                        reasons = health["last_pressure_reasons"]
                        guard_samples.append({"phase": phase, "stale": guard.get("stale") is True,
                                              "reasons": list(reasons) if isinstance(reasons, list) else []})
                        resource_samples[phase].append(resource)
                        if phase == "load" and reasons:
                            telemetry_failure.append("desktop_guard_pressure")
                            telemetry_stop.set()
                    except APIError:
                        code = "api_telemetry_unavailable"
                        if not telemetry_failure:
                            telemetry_failure.append(code)
                        telemetry_stop.set()
                        break
                    except ValueError as exc:
                        message = str(exc)
                        if message in {"scheduler_uncertain", "desktop_guard_stale",
                                       "desktop_guard_pressure", "scheduler_busy",
                                       "api_telemetry_unavailable"}:
                            code = message
                        elif "not ready" in message:
                            code = "desktop_guard_pressure"
                        elif "Desktop Guard" in message:
                            code = "desktop_guard_stale"
                        else:
                            code = "api_telemetry_unavailable"
                        if not telemetry_failure:
                            telemetry_failure.append(code)
                        telemetry_stop.set()
                        break
                    except Exception:
                        if not telemetry_failure:
                            telemetry_failure.append("api_telemetry_unavailable")
                        telemetry_stop.set()
                        break
                telemetry_stop.wait(sample_interval_seconds)

        probe_state.set_phase("baseline")
        sample_thread = threading.Thread(target=sample_loop, name="openhybridai-validation-telemetry",
                                         daemon=True)
        sample_thread.start()
        reason = _wait_phase(baseline_seconds, probe_state, cancel_event, telemetry_failure)
        if reason:
            report["stop_reason"] = reason
            raise _StopValidation(reason)

        probe_state.set_phase("load")
        load_result = run_background_load(
            api, runtime, model, load_seconds, cancel_event=cancel_event,
            stop_check=lambda: bool(_probe_stop_reason(probe_state, cancel_event, telemetry_failure)))
        report["inference"] = {"success_count": load_result["success_count"],
                               "refusal_statuses": load_result["refusal_statuses"],
                               "records": load_result["records"],
                               "requested_duration_seconds": load_result["requested_duration_seconds"],
                               "actual_duration_seconds": load_result["actual_duration_seconds"],
                               "deadline_overrun": load_result["deadline_overrun"]}
        if load_result["cancelled"]:
            report["stop_reason"] = "cancelled"
            raise _StopValidation("cancelled")
        probe_reason = _probe_stop_reason(probe_state, cancel_event, telemetry_failure)
        if probe_reason:
            report["stop_reason"] = probe_reason
            raise _StopValidation(probe_reason)
        if telemetry_failure:
            report["stop_reason"] = telemetry_failure[0]
            raise _StopValidation(telemetry_failure[0])
        if load_result["refusal_statuses"]:
            report["stop_reason"] = "api_refused_inference"
            raise _StopValidation("api_refused_inference")
        if load_result["success_count"] == 0:
            report["stop_reason"] = "no_inference_completed"
            raise _StopValidation("no_inference_completed")

        probe_state.set_phase("recovery")
        reason = _wait_phase(recovery_seconds, probe_state, cancel_event, telemetry_failure)
        if reason:
            report["stop_reason"] = reason
            raise _StopValidation(reason)
        report["stop_reason"] = _visual_evidence_stop_reason(probe_state.snapshot())
        if report["stop_reason"] is None:
            report["status"] = "complete"
    except _StopValidation:
        pass
    except APIError as exc:
        report["stop_reason"] = exc.code
    except ValueError as exc:
        report["stop_reason"] = str(exc) if str(exc) in {
            "scheduler_uncertain", "desktop_guard_stale"} else "preflight_refused"
    finally:
        telemetry_stop.set()
        if sample_thread is not None:
            sample_thread.join(timeout=15)
        if probe is not None:
            probe_state.set_phase("complete")
            probe.close()
    return _finish_report(output, report, probe_state, resource_samples, guard_samples)


class _StopValidation(Exception):
    """Internal control flow for a reportable early stop."""


def _finish_report(output, report, probe_state, resource_samples=None, guard_samples=None):
    raw = probe_state.snapshot()
    phases = raw["phases"]
    baseline = summarize_phase(phases["baseline"]["frame_intervals_ms"],
                               phases["baseline"]["event_delays_ms"], None)
    baseline_median = baseline["frame_interval_ms_p50"]
    report["phases"] = {
        phase: summarize_phase(phases[phase]["frame_intervals_ms"],
                               phases[phase]["event_delays_ms"], baseline_median)
        for phase in _PHASES
    }
    report["display"] = raw["display"]
    report["probe"] = {"rejected_batches": raw["rejected_batches"]}
    resource_samples = resource_samples or {phase: [] for phase in _PHASES}
    report["resources"] = {phase: _summarize_resources(resource_samples[phase])
                           for phase in _PHASES}
    report["desktop_guard"] = _guard_summary(guard_samples or [])
    report["finished_at"] = datetime.now(timezone.utc).isoformat()
    if report["stop_reason"] is not None:
        report["status"] = "incomplete"
    _write_report(output, report)
    return report


def build_parser():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runtime", required=True, help="Explicit configured local runtime name.")
    parser.add_argument("--model", required=True, help="Authorized local model alias.")
    parser.add_argument("--api-port", type=int, default=8765)
    parser.add_argument("--output", required=True, help="New local JSON report path; existing files are not overwritten.")
    parser.add_argument("--baseline-seconds", type=int, default=60)
    parser.add_argument("--load-seconds", type=int, default=180)
    parser.add_argument("--recovery-seconds", type=int, default=60)
    parser.add_argument("--sample-interval-seconds", type=float, default=2.0)
    parser.add_argument("--confirm-exclusive", action="store_true",
                        help="Confirm other API/backend clients and GPU workloads are stopped.")
    parser.add_argument("--confirm-inference", action="store_true",
                        help="Confirm this command may send repeated local background inference requests.")
    return parser


def main(argv=None):
    args = build_parser().parse_args(argv)
    cancel_event = threading.Event()
    previous_handler = signal.getsignal(signal.SIGINT)
    signal.signal(signal.SIGINT, lambda _signum, _frame: cancel_event.set())
    try:
        report = run_validation(
            args.runtime, args.model, args.api_port, args.output,
            args.baseline_seconds, args.load_seconds, args.recovery_seconds,
            args.sample_interval_seconds,
            confirm_exclusive=args.confirm_exclusive,
            confirm_inference=args.confirm_inference,
            cancel_event=cancel_event,
        )
        print(json.dumps({"status": report["status"], "stop_reason": report["stop_reason"],
                          "report": str(Path(args.output).expanduser())}, ensure_ascii=False))
        return 0 if report["status"] == "complete" else 1
    except (ValueError, OSError, FileExistsError) as exc:
        print(f"Desktop validation: {exc}")
        return 2
    finally:
        signal.signal(signal.SIGINT, previous_handler)


if __name__ == "__main__":
    raise SystemExit(main())
