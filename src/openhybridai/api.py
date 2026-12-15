"""Loopback-only HTTP API for local diagnostics and inference."""

import json
import os
import sqlite3
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from importlib.resources import files
from urllib.parse import urlsplit

from . import __version__
from .capabilities import CapabilityRegistry
from .config import load_config, select_runtime, probe_runtimes
from .discovery import discover_system
from .desktop_guard import evaluate_guard
from .adaptive import AdaptiveResourceManager
from .resources import collect_resources
from .router import route_local, route_resident, RoutingError
from .intelligent_router import PerformanceHistory, route_intelligent
from .scheduler import InferenceAdmission, valid_priority
from .resource_admission import ResourceAdmission
from .policy import PolicyEngine
from .runtime import create_runtime, valid_keep_alive_seconds
from .runtime_contract import DispatchRefused, RuntimeAdapterError
from .state import StateStore
from .storage import StoragePaths
from .storage_guard import StorageGuardError
from .managed_dispatch import ManagedDispatch, guard_configuration
from .nvidia_api import (
    NVIDIAAPIError,
    configured as nvidia_api_configured,
    generate as generate_nvidia,
    save_api_key as save_nvidia_api_key,
)
from .model_catalog import (
    ModelPullManager,
    catalog as catalog_models,
    model_entry,
    persist_authorized_model,
)

_MAX_BODY_BYTES = 1024 * 1024
_BOLT_MODEL = "nemotron-3.5-bolt:e4b-q4_K_M"
_GUI_ASSETS = {
    "/": ("gui/index.html", "text/html; charset=utf-8"),
    "/assets/app.css": ("gui/app.css", "text/css; charset=utf-8"),
    "/assets/app.js": ("gui/app.js", "text/javascript; charset=utf-8"),
}
_GUI_CSP = ("default-src 'none'; script-src 'self'; style-src 'self'; "
            "connect-src 'self'; img-src 'none'; font-src 'none'; "
            "base-uri 'none'; form-action 'none'; frame-ancestors 'none'")


class BoundedHTTPServer(ThreadingHTTPServer):
    """Bound active handler threads; close excess connections."""

    def __init__(self, *args, **kwargs):
        self.slots = threading.BoundedSemaphore(8)
        self.resource_manager = None
        self.residency_manager = None
        self.model_pull_manager = None
        super().__init__(*args, **kwargs)

    def server_close(self):
        if self.residency_manager is not None:
            # Stop accepting connections and join non-daemon request handlers
            # before destroying an owned idle manager. Guard remains available.
            try:
                super().server_close()
            finally:
                try:
                    self.residency_manager.close()
                finally:
                    if self.resource_manager is not None:
                        self.resource_manager.close()
        else:
            try:
                if self.resource_manager is not None:
                    self.resource_manager.close()
            finally:
                super().server_close()

    def process_request(self, request, client_address):
        if not self.slots.acquire(blocking=False):
            self.shutdown_request(request)
            return
        try:
            super().process_request(request, client_address)
        except BaseException:
            self.slots.release()
            raise

    def process_request_thread(self, request, client_address):
        try:
            super().process_request_thread(request, client_address)
        finally:
            self.slots.release()



def make_server(port=8765):
    if not 1 <= port <= 65535:
        raise ValueError("Port must be between 1 and 65535.")
    paths = StoragePaths.from_environment()
    paths.require_ready()
    config = load_config(paths)
    store = StateStore(paths.state_dir / "openhybridai.sqlite3",
                       guard=lambda: paths.require_ready("state"))

    parallel = config["concurrency"]["enabled"]
    managed_enabled = config["managed_execution"]["enabled"]
    mixed = config["managed_execution"]["mixed_concurrency"]
    residency = bool(config["managed_execution"]["resident_idle_seconds"])
    guard_view = guard_configuration(config) if managed_enabled else config
    admission_config = {**guard_view, "concurrency": {
        **config["concurrency"], "runtime_budgets": {
            **config["concurrency"]["runtime_budgets"],
            **config["managed_execution"]["startup_budgets"]}}} if mixed else config
    admission = (ResourceAdmission(admission_config,
                                   managed_names=config["managed_runtimes"] if mixed else (),
                                   residency_enabled=residency)
                 if parallel else InferenceAdmission())
    performance = PerformanceHistory()
    manager = AdaptiveResourceManager(guard_view, lambda: collect_resources())
    managed = (ManagedDispatch(config, paths, manager, store,
                               admission=admission if mixed else None)
               if managed_enabled else None)

    def client(name=None):
        _, settings = select_runtime(config, name)
        return create_runtime(**settings)

    class Handler(BaseHTTPRequestHandler):
        server_version = "OpenHybridAI/" + __version__

        def setup(self):
            super().setup()
            self.connection.settimeout(10)

        def _trusted_request(self):
            expected = f"127.0.0.1:{self.server.server_port}"
            origin = self.headers.get_all("Origin")
            if (self.headers.get_all("Host") != [expected]
                    or (origin is not None and origin != [f"http://{expected}"])
                    or self.headers.get("Transfer-Encoding") is not None):
                self._send_json(403, {"error": "Untrusted local request."})
                return False
            return True

        def log_message(self, _format, *_args):
            return

        def _send_json(self, status, payload):
            body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def _send_gui_asset(self, route):
            asset = _GUI_ASSETS.get(route)
            if asset is None:
                return False
            resource_path, content_type = asset
            body = files("openhybridai").joinpath(*resource_path.split("/")).read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Content-Security-Policy", _GUI_CSP)
            self.send_header("Referrer-Policy", "no-referrer")
            self.end_headers()
            self.wfile.write(body)
            return True

        def do_GET(self):
            if not self._trusted_request():
                return
            try:
                self._get()
            except StorageGuardError as exc:
                self._send_json(503, {"error": str(exc)})

        def _get(self):
            route = urlsplit(self.path).path
            if self._send_gui_asset(route):
                return
            if route not in {"/v1/storage", "/v1/system", "/v1/resources"}:
                paths.require_ready()
            if route == "/health":
                self._send_json(200, {
                    "status": "ok", "version": __version__, "execution": "local-only"
                })
            elif route == "/v1/system":
                self._send_json(200, discover_system().to_dict())
            elif route == "/v1/resources":
                self._send_json(200, collect_resources())
            elif route == "/v1/storage":
                status = paths.status()
                self._send_json(200 if status["ready"] else 503, status)
            elif route == "/v1/runtimes":
                result = {"default_runtime": config["default_runtime"],
                          "runtimes": probe_runtimes(config)}
                if managed is not None:
                    result["managed_runtimes"] = {
                        name: {"engine": settings["engine"], "backend": settings["backend"],
                               "gpu_pci_address": settings["gpu_pci_address"],
                               "allowed_models": [settings["model_alias"]],
                               "state": "configured", "explicit_only": True,
                               "cuda_cache_enabled": settings["cuda_cache_enabled"]}
                        for name, settings in config["managed_runtimes"].items()}
                self._send_json(200, result)
            elif route == "/v1/models/catalog":
                self._send_json(200, catalog_models(config))
            elif route.startswith("/v1/models/download/"):
                job_id = route.removeprefix("/v1/models/download/")
                if (len(job_id) != 32 or any(character not in "0123456789abcdef" for character in job_id)):
                    self._send_json(404, {"error": "Model download not found."})
                    return
                job = self.server.model_pull_manager.get(job_id)
                self._send_json(200 if job else 404, job or {"error": "Model download not found."})
            elif route == "/v1/chat/status":
                bolt = _BOLT_MODEL
                amd_models = config["runtimes"].get("amd", {}).get("allowed_models", [])
                self._send_json(200, {
                    "bolt": {"model": bolt, "runtime": "amd",
                             "authorized": bolt in amd_models},
                    "nvidia_ultra": {
                        "model": "nvidia/nemotron-3-ultra-550b-a55b",
                        "configured": nvidia_api_configured(),
                    },
                })
            elif route == "/v1/settings/nvidia":
                settings = {"configured": nvidia_api_configured()}
                if os.name == "nt":
                    settings["environment_only"] = True
                self._send_json(200, settings)
            elif route == "/v1/runtimes/ollama" or route.startswith("/v1/runtimes/ollama/"):
                name = None if route == "/v1/runtimes/ollama" else route.removeprefix("/v1/runtimes/ollama/")
                try:
                    selected, settings = select_runtime(config, name)
                except ValueError:
                    self._send_json(404, {"error": "Unknown local runtime."})
                    return
                try:
                    self._send_json(200, {**client(selected).status(), "runtime": selected,
                                          "base_url": settings["base_url"]})
                except (RuntimeAdapterError, ValueError) as exc:
                    self._send_json(503, {"state": "unavailable", "runtime": selected, "error": str(exc)})
            elif route == "/v1/residency" or route.startswith("/v1/residency/"):
                name = None if route == "/v1/residency" else route.removeprefix("/v1/residency/")
                try:
                    selected, _ = select_runtime(config, name)
                except ValueError:
                    self._send_json(404, {"error": "Unknown local runtime."})
                    return
                try:
                    result = client(selected).residency()
                except (RuntimeAdapterError, ValueError):
                    self._send_json(503, {"runtime": selected, "state": "unavailable",
                                          "models": None, "reported_model_count": None,
                                          "omitted_model_count": None,
                                          "total_reported_vram_bytes": None,
                                          "error": "Resident model information unavailable."})
                    return
                self._send_json(200, {"runtime": selected, **result})
            elif route == "/v1/capabilities":
                system = discover_system()
                statuses = probe_runtimes(config)
                registry = CapabilityRegistry.from_discovery(
                    system, statuses[config["default_runtime"]], store.validated_backends(),
                    runtime_statuses=None if config["legacy_ollama"] else statuses
                )
                self._send_json(200, registry.to_dict())
            elif route == "/v1/scheduler":
                snapshot = admission.snapshot()
                if managed is not None:
                    snapshot["managed_execution_enabled"] = True
                    snapshot["execution_state_uncertain"] = (managed.uncertain.is_set()
                                                             or snapshot.get("execution_state_uncertain", False))
                    if mixed:
                        snapshot["mixed_concurrency_enabled"] = True
                    if residency:
                        snapshot["managed_resident_idle_seconds"] = managed.idle_seconds
                self._send_json(200, snapshot)
            elif route == "/v1/desktop-guard":
                self._send_json(200, manager.status())
            elif route == "/v1/events":
                self._send_json(200, {"events": store.recent_events()})
            else:
                self._send_json(404, {"error": "Endpoint not found."})

        def do_POST(self):
            if not self._trusted_request():
                return
            try:
                self._post()
            except StorageGuardError as exc:
                self._send_json(503, {"error": str(exc)})

        def _post(self):
            route = urlsplit(self.path).path
            if route not in {"/v1/inference", "/v1/nvidia/chat", "/v1/settings/nvidia",
                             "/v1/models/download", "/v1/models/analyze"}:
                self._send_json(404, {"error": "Endpoint not found."})
                return
            if (self.headers.get_content_type() != "application/json"
                    or len(self.headers.get_all("Content-Length", [])) != 1):
                self._send_json(400, {"error": "Expected JSON and one Content-Length."})
                return
            try:
                length = int(self.headers.get("Content-Length", "0"))
            except ValueError:
                self._send_json(400, {"error": "Invalid Content-Length."})
                return
            if length < 1 or length > _MAX_BODY_BYTES:
                self._send_json(413, {"error": "Request body is empty or too large."})
                return
            try:
                payload = json.loads(self.rfile.read(length).decode("utf-8"))
            except (UnicodeDecodeError, json.JSONDecodeError, TimeoutError):
                self._send_json(400, {"error": "Request body must be valid UTF-8 JSON."})
                return
            if not isinstance(payload, dict):
                self._send_json(400, {"error": "Request body must be a JSON object."})
                return
            if route == "/v1/models/analyze":
                if set(payload) != {"confirmed"}:
                    self._send_json(400, {"error": "Expected only analysis confirmation."})
                    return
                if payload.get("confirmed") is not True:
                    self._send_json(403, {"error": "Confirm local setup analysis first."})
                    return
                try:
                    result = catalog_models(config, analyze=True)
                except (OSError, ValueError, RuntimeError):
                    self._send_json(503, {"error": "Setup analysis unavailable."})
                    return
                self._send_json(200, result)
                return
            if route == "/v1/models/download":
                if set(payload) != {"runtime", "model", "confirmed"}:
                    self._send_json(400, {"error": "Unsupported model download fields."})
                    return
                runtime_name, alias = payload.get("runtime"), payload.get("model")
                if (not isinstance(runtime_name, str) or not isinstance(alias, str)
                        or payload.get("confirmed") is not True):
                    self._send_json(403, {"error": "Confirm the selected local model download first."})
                    return
                definition = model_entry(alias)
                if definition is None or runtime_name not in config["runtimes"]:
                    self._send_json(400, {"error": "Model or runtime is not in the curated catalog."})
                    return
                if probe_runtimes(config).get(runtime_name, {}).get("state") != "available":
                    self._send_json(503, {"error": "Selected Ollama runtime is unavailable."})
                    return
                settings = config["runtimes"][runtime_name]
                try:
                    job = self.server.model_pull_manager.start(
                        runtime_name, alias, settings["base_url"])
                except RuntimeError:
                    self._send_json(409, {"error": "Another model download is already running."})
                    return
                except ValueError:
                    self._send_json(400, {"error": "Model download request is not supported."})
                    return
                self._send_json(202, job)
                return
            if route == "/v1/settings/nvidia":
                if set(payload) != {"api_key"} or not isinstance(payload.get("api_key"), str):
                    self._send_json(400, {"error": "Expected one text API key field."})
                    return
                try:
                    save_nvidia_api_key(payload["api_key"])
                except ValueError as exc:
                    self._send_json(400, {"error": str(exc)})
                    return
                except OSError:
                    self._send_json(503, {"error": "Could not save the API key securely."})
                    return
                self._send_json(200, {"configured": nvidia_api_configured()})
                return
            if route == "/v1/nvidia/chat":
                if set(payload) != {"prompt", "confirmed"}:
                    self._send_json(400, {"error": "Unsupported NVIDIA chat fields."})
                    return
                if payload.get("confirmed") is not True:
                    self._send_json(403, {"error": "NVIDIA submission requires explicit confirmation."})
                    return
                decision = PolicyEngine().evaluate(
                    "nvidia-api", "text-generation", user_approved=True)
                if not decision.allowed:
                    self._send_json(403, {"error": decision.reason})
                    return
                if not isinstance(payload.get("prompt"), str):
                    self._send_json(400, {"error": "A prompt is required."})
                    return
                if not nvidia_api_configured():
                    self._send_json(503, {"error": "NVIDIA API is not configured."})
                    return
                try:
                    answer = generate_nvidia(payload["prompt"])
                except ValueError as exc:
                    self._send_json(400, {"error": str(exc)})
                    return
                except NVIDIAAPIError as exc:
                    self._send_json(502, {"error": str(exc)})
                    return
                self._send_json(200, {
                    "provider": "nvidia-api",
                    "model": "nvidia/nemotron-3-ultra-550b-a55b",
                    "response": answer,
                })
                return
            if set(payload) - {"model", "prompt", "provider", "runtime", "auto_route", "priority", "keep_alive_seconds", "prefer_resident", "include_metrics", "intelligent_route"}:
                self._send_json(400, {"error": "Unsupported inference fields."})
                return
            provider = payload.get("provider", "local")
            if provider != "local":
                self._send_json(403, {"error": "Only local execution is allowed."})
                return
            model, prompt = payload.get("model"), payload.get("prompt")
            if not isinstance(model, str) or not isinstance(prompt, str):
                self._send_json(400, {"error": "Fields 'model' and 'prompt' are required."})
                return
            include_metrics = payload.get("include_metrics", False)
            if type(include_metrics) is not bool:
                self._send_json(400, {"error": "include_metrics must be a boolean."})
                return
            generation_options = {}
            if "keep_alive_seconds" in payload:
                seconds = payload["keep_alive_seconds"]
                if not valid_keep_alive_seconds(seconds):
                    self._send_json(400, {"error": "keep_alive_seconds must be an integer from 1 to 300."})
                    return
                generation_options["keep_alive_seconds"] = seconds
            priority = payload.get("priority", "foreground")
            auto = payload.get("auto_route", False)
            prefer_resident = payload.get("prefer_resident", False)
            intelligent = payload.get("intelligent_route", False)
            routing_report = None
            try:
                if type(intelligent) is not bool:
                    raise ValueError("intelligent_route must be a boolean.")
                if intelligent and (auto is not True or prefer_resident is not False
                                    or not parallel or not manager.enabled):
                    raise ValueError("Intelligent routing requires auto_route, parallel admission and adaptive Desktop Guard; do not combine with prefer_resident.")
                if type(prefer_resident) is not bool:
                    raise ValueError("prefer_resident must be a boolean.")
                if prefer_resident and (auto is not True or not manager.enabled):
                    raise ValueError("Resident preference requires automatic routing and adaptive Desktop Guard.")
                if not valid_priority(priority) or not isinstance(auto, bool):
                    raise ValueError("Invalid priority or auto_route.")
                if "runtime" in payload and not isinstance(payload["runtime"], str):
                    raise ValueError("Runtime must be a configured identifier.")
                if auto and "runtime" in payload:
                    raise ValueError("Automatic and explicit runtime selection are mutually exclusive.")
                requested = payload.get("runtime")
                is_managed = (managed is not None and not auto
                              and requested in config["managed_runtimes"])
                name = requested if is_managed else (
                    None if auto else select_runtime(config, requested)[0])
                if is_managed and generation_options:
                    raise ValueError("keep_alive_seconds is unsupported for managed runtimes.")
            except ValueError as exc:
                self._send_json(400, {"error": str(exc)})
                return
            if model == _BOLT_MODEL:
                if auto or requested != "amd" or is_managed:
                    self._send_json(403, {"error": "Nemotron Bolt is restricted to the AMD Ollama runtime."})
                    return
                generation_options.update(num_ctx=8192, num_predict=512)
            if is_managed and model != config["managed_runtimes"][name]["model_alias"]:
                self._send_json(403, {"error": "Model is not explicitly authorized."})
                return
            paths.require_ready()
            decision = PolicyEngine().evaluate("local", "text-generation")
            if not decision.allowed:
                self._send_json(403, {"error": decision.reason})
                return
            if intelligent:
                try:
                    name, routing_report = route_intelligent(
                        config, model, store.validated_backends(), performance, admission,
                        priority, allow_managed=not generation_options)
                    is_managed = managed is not None and name in config["managed_runtimes"]
                    paths.require_ready()
                    store.record_event("intelligent_routing", "selected", details=routing_report)
                except (RoutingError, ValueError, RuntimeAdapterError):
                    store.record_event("intelligent_routing", "declined", details={"priority": priority})
                    self._send_json(503, {"error": "No eligible intelligent routing candidate."})
                    return
            slot = name
            acquired = (admission.acquire(priority, slot, exclusive=True) if intelligent
                        else admission.acquire(priority, slot) if parallel else admission.acquire(priority))
            if not acquired:
                uncertain = parallel and admission.snapshot()["execution_state_uncertain"]
                self._send_json(503, {"error": "Local inference admission unavailable." if uncertain
                                     else "Local inference queue is full or wait expired.",
                                     **({"reasons": ["execution_state_uncertain"]} if uncertain else {})})
                return
            keep_resident = False
            try:
                paths.require_ready()
                if managed is not None:
                    try:
                        if not mixed:
                            managed.require_clear()
                        if is_managed:
                            metrics = {}
                            if include_metrics or parallel:
                                answer, metrics = managed.run(name, model, prompt, priority, include_metrics=True)
                            else:
                                answer = managed.run(name, model, prompt, priority)
                            paths.require_ready()
                            store.record_event("inference", "completed", details={
                                "provider": "local", "runtime": name, "priority": priority,
                                "selection": "intelligent" if intelligent else "explicit", "engine": "llama.cpp"})
                            if parallel:
                                performance.record(name, model, name, metrics.get("backend"), managed=True)
                            self._send_json(200, {"provider": "local", "runtime": name,
                                                  "model": model, "response": answer,
                                                  **({"metrics": metrics} if include_metrics else {}),
                                                  **({"routing": routing_report} if intelligent else {})})
                            keep_resident = True
                            return
                    except DispatchRefused as exc:
                        store.record_event("inference_dispatch", "declined", details={
                            "runtime": name, "priority": priority, "reasons": exc.reasons})
                        self._send_json(503, {"error": str(exc), "reasons": exc.reasons})
                        return
                    except (RuntimeAdapterError, ValueError) as exc:
                        store.record_event("inference", "failed", details={
                            "provider": "local", "runtime": name, "priority": priority})
                        self._send_json(503, {"error": "Managed inference failed.",
                                              "execution_state_uncertain": (managed.uncertain.is_set()
                                                  or (parallel and admission.snapshot()["execution_state_uncertain"]))})
                        return
                if auto and not intelligent:
                    try:
                        validated = store.validated_backends()
                        if prefer_resident:
                            name = route_resident(config, model, validated, priority)
                        else:
                            name = route_local(config, model, validated)
                    except (RoutingError, ValueError) as exc:
                        self._send_json(503, {"error": str(exc)})
                        return
                paths.require_ready()
                runtime = None
                if parallel:
                    # Diagnostic calls only. No generation before validation and fresh checks.
                    if model not in config["runtimes"][name]["allowed_models"]:
                        self._send_json(403, {"error": "Model is not explicitly authorized."})
                        return
                    try:
                        runtime = client(name)
                        status = runtime.status()
                        if (status.get("state") != "available"
                                or model not in status.get("authorized_models", [])
                                or status.get("validation_key") not in store.validated_backends()):
                            self._send_json(503, {"error": "Concurrent admission requires a validated available runtime."})
                            return
                    except (RuntimeAdapterError, ValueError):
                        self._send_json(503, {"error": "Concurrent runtime validation failed."})
                        return
                observed_at = epoch = None
                if config["desktop_guard"]["enabled"]:
                    audit = {}
                    try:
                        if manager.enabled:
                            reasons, audit = manager.check(name, priority)
                            observed_at = audit.pop("fresh_started_monotonic", None)
                            epoch = audit.pop("observation_epoch", None)
                        else:
                            reasons = evaluate_guard(config, name, priority, collect_resources())
                    except Exception:
                        reasons = ["telemetry_unavailable"]
                    paths.require_ready()
                    store.record_event("desktop_guard", "deferred" if reasons else "allowed",
                                       details={"runtime": name, "priority": priority,
                                                "reasons": reasons, **audit})
                    if reasons:
                        self._send_json(503, {"error": "Desktop Guard declined new inference.",
                                              "reasons": reasons})
                        return
                if parallel:
                    reasons = manager.decision_reasons(observed_at, epoch)
                    if reasons:
                        store.record_event("resource_reservation", "declined",
                                           details={"runtime": name, "priority": priority, "reasons": reasons})
                        self._send_json(503, {"error": "Resource reservation declined.", "reasons": reasons})
                        return
                    reasons, reservation = admission.reserve(
                        slot, name, audit.get("fresh_metrics", {}), observed_at=observed_at)
                    paths.require_ready()
                    store.record_event("resource_reservation", "declined" if reasons else "reserved",
                                       details={**reservation, "priority": priority})
                    if reasons:
                        self._send_json(503, {"error": "Resource reservation declined.", "reasons": reasons})
                        return
                paths.require_ready()
                if runtime is None:
                    runtime = client(name)
                if manager.enabled:
                    reasons = manager.decision_reasons(observed_at, epoch)
                    if not reasons and parallel and admission.snapshot()["execution_state_uncertain"]:
                        reasons = ["execution_state_uncertain"]
                    if reasons:
                        store.record_event("inference_dispatch", "declined",
                                           details={"runtime": name, "priority": priority,
                                                    "reasons": reasons})
                        self._send_json(503, {"error": "Inference dispatch declined.", "reasons": reasons})
                        return
                dispatch_committed = False

                def before_send():
                    nonlocal dispatch_committed
                    paths.require_ready()
                    def commit():
                        return manager.commit_decision(
                            observed_at, epoch,
                            (lambda: admission.authorize_dispatch(slot, observed_at)) if parallel else None)
                    reasons = (managed.require_ollama_clear(name, authorize=commit)
                               if managed is not None else commit())
                    if reasons:
                        raise DispatchRefused(reasons)
                    dispatch_committed = True

                try:
                    if manager.enabled:
                        answer = runtime.generate(model, prompt, before_send=before_send, **generation_options)
                    else:
                        answer = runtime.generate(model, prompt, **generation_options)
                except DispatchRefused as exc:
                    store.record_event("inference_dispatch", "declined",
                                       details={"runtime": name, "priority": priority,
                                                "reasons": exc.reasons})
                    self._send_json(503, {"error": str(exc), "reasons": exc.reasons})
                    return
                except (RuntimeAdapterError, ValueError) as exc:
                    if managed is not None and not mixed and dispatch_committed:
                        managed.uncertain.set()
                    if parallel and dispatch_committed:
                        # A failure after authorization does not prove generation stopped.
                        admission.mark_uncertain()
                    store.record_event("inference", "failed", details={"provider": "local", "runtime": name, "priority": priority, "selection": "intelligent" if intelligent else "auto" if auto else "explicit"})
                    self._send_json(503, {"error": str(exc)})
                    return
                except BaseException:
                    if managed is not None and not mixed and dispatch_committed:
                        managed.uncertain.set()
                    if parallel and dispatch_committed:
                        admission.mark_uncertain()
                    raise
                paths.require_ready()
                store.record_event("inference", "completed", details={"provider": "local", "runtime": name, "priority": priority, "selection": "intelligent" if intelligent else "auto" if auto else "explicit"})
                store.record_event(
                    "backend_validation", "completed",
                    details={"backend": runtime.validation_key, "runtime": name,
                             "evidence": "completed local inference response"},
                )
                if parallel:
                    performance.record(name, model, runtime.validation_key, getattr(runtime, "last_metrics", None))
                self._send_json(200, {"provider": "local", "runtime": name, "model": model, "response": answer,
                                      **({"metrics": {"backend": getattr(runtime, "last_metrics", None)}}
                                         if include_metrics else {}),
                                      **({"routing": routing_report} if intelligent else {})})
            finally:
                if parallel:
                    released = (managed.finish_request(slot, keep=keep_resident)
                                if residency and is_managed else admission.release(slot))
                    if released is not None:
                        try:
                            store.record_event("resource_reservation", "released", details=released)
                        except (StorageGuardError, OSError, sqlite3.Error, ValueError):
                            # In-memory capacity is already released; never mask the HTTP result.
                            pass
                else:
                    admission.release()

    server = BoundedHTTPServer(("127.0.0.1", port), Handler)
    server.resource_manager = manager
    server.model_pull_manager = ModelPullManager(
        lambda runtime, alias: persist_authorized_model(paths, config, runtime, alias))
    if residency:
        server.residency_manager = managed
        server.daemon_threads = False
    try:
        manager.start()
        if residency:
            managed.start()
    except BaseException:
        server.server_close()
        raise
    return server


def serve(port=8765):
    server = make_server(port)
    print(f"OpenHybridAI API listening on http://127.0.0.1:{port}")
    print("Cloud execution is disabled. Press Ctrl+C to stop.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
