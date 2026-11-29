"""Loopback-only HTTP API for local diagnostics and inference."""

import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit

from . import __version__
from .capabilities import CapabilityRegistry
from .config import load_config
from .discovery import discover_system
from .policy import PolicyEngine
from .runtime import OllamaClient, OllamaError
from .state import StateStore
from .storage import StoragePaths
from .storage_guard import StorageGuardError

_MAX_BODY_BYTES = 1024 * 1024


def make_server(port=8765):
    if not 1 <= port <= 65535:
        raise ValueError("Port must be between 1 and 65535.")
    paths = StoragePaths.from_environment()
    paths.require_ready()
    config = load_config(paths)
    store = StateStore(paths.state_dir / "openhybridai.sqlite3",
                       guard=lambda: paths.require_ready("state"))

    class Handler(BaseHTTPRequestHandler):
        server_version = "OpenHybridAI/" + __version__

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

        def do_GET(self):
            try:
                self._get()
            except StorageGuardError as exc:
                self._send_json(503, {"error": str(exc)})

        def _get(self):
            route = urlsplit(self.path).path
            if route not in {"/v1/storage", "/v1/system"}:
                paths.require_ready()
            if route == "/health":
                self._send_json(200, {
                    "status": "ok", "version": __version__, "execution": "local-only"
                })
            elif route == "/v1/system":
                self._send_json(200, discover_system().to_dict())
            elif route == "/v1/storage":
                status = paths.status()
                self._send_json(200 if status["ready"] else 503, status)
            elif route == "/v1/runtimes/ollama":
                try:
                    self._send_json(200, OllamaClient(config["ollama"]["base_url"]).status())
                except (OllamaError, ValueError) as exc:
                    self._send_json(503, {"state": "unavailable", "error": str(exc)})
            elif route == "/v1/capabilities":
                system = discover_system()
                try:
                    ollama = OllamaClient(config["ollama"]["base_url"]).status()
                except (OllamaError, ValueError) as exc:
                    ollama = {"state": "unavailable", "error": str(exc)}
                registry = CapabilityRegistry.from_discovery(
                    system, ollama, store.validated_backends()
                )
                self._send_json(200, registry.to_dict())
            elif route == "/v1/events":
                self._send_json(200, {"events": store.recent_events()})
            else:
                self._send_json(404, {"error": "Endpoint not found."})

        def do_POST(self):
            try:
                self._post()
            except StorageGuardError as exc:
                self._send_json(503, {"error": str(exc)})

        def _post(self):
            if urlsplit(self.path).path != "/v1/inference":
                self._send_json(404, {"error": "Endpoint not found."})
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
            except (UnicodeDecodeError, json.JSONDecodeError):
                self._send_json(400, {"error": "Request body must be valid UTF-8 JSON."})
                return
            if not isinstance(payload, dict):
                self._send_json(400, {"error": "Request body must be a JSON object."})
                return
            model, prompt = payload.get("model"), payload.get("prompt")
            if not isinstance(model, str) or not isinstance(prompt, str):
                self._send_json(400, {"error": "Fields 'model' and 'prompt' are required."})
                return
            paths.require_ready()
            decision = PolicyEngine().evaluate("local", "text-generation")
            if not decision.allowed:
                self._send_json(403, {"error": decision.reason})
                return
            try:
                answer = OllamaClient(config["ollama"]["base_url"]).generate(model, prompt)
            except (OllamaError, ValueError) as exc:
                store.record_event(
                    "inference", "failed", details={"model": model, "provider": "local"}
                )
                self._send_json(503, {"error": str(exc)})
                return
            paths.require_ready()
            store.record_event(
                "inference", "completed", details={"model": model, "provider": "local"}
            )
            store.record_event(
                "backend_validation", "completed",
                details={
                    "backend": "runtime:ollama",
                    "evidence": "successful local inference",
                    "model": model,
                },
            )
            self._send_json(
                200, {"provider": "local", "model": model, "response": answer}
            )

    return ThreadingHTTPServer(("127.0.0.1", port), Handler)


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
