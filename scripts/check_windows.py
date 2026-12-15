"""Exercise an installed package against a disposable loopback Ollama fixture."""

import http.client
import json
import os
from pathlib import Path
import socket
import sys
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

from openhybridai import api
from openhybridai.config import load_config
from openhybridai.model_catalog import persist_authorized_model
from openhybridai.storage import StoragePaths

MODEL = "qwen3:1.7b-q4_K_M"


class Fixture(BaseHTTPRequestHandler):
    def do_GET(self):
        data = {
            "/api/version": {"version": "0.40.19"},
            "/api/tags": {"models": [{"name": MODEL}]},
            "/api/show": {"details": {"format": "gguf"}},
            "/api/generate": {"model": MODEL, "response": "ok", "done": True},
        }[self.path]
        self.send_response(200)
        self.end_headers()
        self.wfile.write(json.dumps(data).encode())

    do_POST = do_GET


def request(port, path, payload=None, expected=200):
    client = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
    try:
        client.request("GET" if payload is None else "POST", path,
                       None if payload is None else json.dumps(payload),
                       {"Content-Type": "application/json", "Origin": f"http://127.0.0.1:{port}"})
        response = client.getresponse()
        data = response.read()
        assert response.status == expected, (path, response.status)
        return data if path == "/" else json.loads(data)
    finally:
        client.close()


def exercise(root, fixture):
    for key in list(os.environ):
        if key.startswith(("NVIDIA_", "OPENHYBRIDAI_")):
            del os.environ[key]
    for role in ("CONFIG", "STATE", "ASSETS"):
        os.environ[f"OPENHYBRIDAI_{role}_DIR"] = str(root / role)
    paths = StoragePaths.from_environment()
    paths.ensure_directories()
    config = paths.config_dir / "config.json"
    config.write_text(json.dumps({"ollama": {"allowed_models": [],
                      "base_url": f"http://127.0.0.1:{fixture.server_port}"}}), encoding="utf-8")
    persist_authorized_model(paths, load_config(), "default", MODEL)
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
    with api.make_server(port) as server:
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            assert b"chat-form" in request(port, "/")
            assert request(port, "/health")["status"] == "ok"
            request(port, "/v1/system")
            resources = request(port, "/v1/resources")
            if os.name == "nt":
                assert resources["memory"]["total_bytes"] > 0
                assert request(port, "/v1/settings/nvidia")["environment_only"]
                request(port, "/v1/settings/nvidia", {"api_key": "dummy"}, 503)
            routes = request(port, "/v1/runtimes")["runtimes"]
            assert routes["default"]["authorized_models"] == [MODEL]
            result = request(port, "/v1/inference", {"model": MODEL, "runtime": "default",
                             "provider": "local", "prompt": "test"})
            assert result["response"] == "ok"
        finally:
            server.shutdown()


if __name__ == "__main__":
    assert not sys.flags.optimize and Path(api.__file__).resolve().is_relative_to(Path(sys.prefix).resolve())
    with tempfile.TemporaryDirectory(dir=Path.home(), prefix="OpenHybridAI teste ") as tmp, \
            HTTPServer(("127.0.0.1", 0), Fixture) as fixture:
        threading.Thread(target=fixture.serve_forever, daemon=True).start()
        try:
            exercise(Path(tmp), fixture)
        finally:
            fixture.shutdown()
    print("PASS: installed API, storage, hardware, catalog, local simulated inference")
