import http.client
import json
import socket
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch

from openhybridai.api import make_server
from openhybridai.runtime import OllamaError
from openhybridai.runtime_contract import RuntimeAdapterError
from openhybridai.storage import StoragePaths


class LocalAPITests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        root = Path(self.temp.name)
        paths = StoragePaths(root / "config", root / "state", root / "assets")
        paths.config_dir.mkdir()
        (paths.config_dir / "config.json").write_text(json.dumps({"ollama": {
            "default_runtime": "nvidia", "runtimes": {
                "nvidia": {"base_url": "127.0.0.1:11434", "allowed_models": ["test:tag"]},
                "amd": {"base_url": "127.0.0.1:11435", "allowed_models": ["amd:tag"]}}},
            "managed_runtimes": {"llama-amd": {
                "engine": "llama.cpp", "image_id": "a" * 64,
                "model_file": str(paths.assets_dir / "model.gguf"),
                "model_sha256": "b" * 64, "model_alias": "test:tag",
                "backend": "vulkan", "device": "0000:2d:00.0",
                "gpu_pci_address": "0000:2d:00.0", "expected_build": "b12843-918fe468d"
            }}}))
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]
        with patch("openhybridai.api.StoragePaths.from_environment", return_value=paths):
            self.server = make_server(port)
        self.addCleanup(self.server.server_close)
        thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        thread.start()
        self.addCleanup(self.server.shutdown)

    def request(self, payload, headers=None):
        conn = http.client.HTTPConnection("127.0.0.1", self.server.server_port, timeout=3)
        try:
            conn.request("POST", "/v1/inference", json.dumps(payload),
                         headers=headers or {"Content-Type": "application/json"})
            with conn.getresponse() as response:
                response.read()
                return response.status
        finally:
            conn.close()

    def get(self, path, headers=None):
        conn = http.client.HTTPConnection("127.0.0.1", self.server.server_port, timeout=3)
        try:
            conn.request("GET", path, headers=headers or {})
            with conn.getresponse() as response:
                body = response.read()
                response_headers = {key.lower(): value for key, value in response.getheaders()}
                return response.status, response_headers, body
        finally:
            conn.close()

    def test_gui_root_and_fixed_assets_have_security_headers(self):
        for path, content_type, marker in (
                ("/", "text/html; charset=utf-8", b"OpenHybridAI"),
                ("/assets/app.css", "text/css; charset=utf-8", b"font-family"),
                ("/assets/app.js", "text/javascript; charset=utf-8", b"getJson")):
            with self.subTest(path=path):
                status, headers, body = self.get(path)
                self.assertEqual(status, 200)
                self.assertEqual(headers["content-type"], content_type)
                self.assertEqual(headers["cache-control"], "no-store")
                self.assertEqual(headers["x-content-type-options"], "nosniff")
                self.assertIn("default-src 'none'", headers["content-security-policy"])
                self.assertIn(marker, body)

    def test_gui_static_routes_preserve_host_and_origin_checks(self):
        for headers in ({"Origin": "https://example.invalid"},
                        {"Host": "example.invalid"}):
            status, _response_headers, _body = self.get("/", headers)
            self.assertEqual(status, 403)

    def test_gui_does_not_serve_unknown_or_traversal_like_asset_paths(self):
        for path in ("/private", "/assets/../api.py", "/assets/%2e%2e/api.py"):
            with self.subTest(path=path):
                status, _headers, _body = self.get(path)
                self.assertEqual(status, 404)

    def test_hardware_and_resource_routes_return_read_only_payloads(self):
        system = {"operating_system": "Linux", "cpu_model": "CPU test",
                  "logical_cores": 8, "memory_total_bytes": 4096, "gpus": [], "tools": {}}
        resources = {"cpu": {"utilization_percent": 12.5},
                     "memory": {"total_bytes": 4096, "available_bytes": 2048}, "gpus": []}
        with patch("openhybridai.api.discover_system") as discover, \
             patch("openhybridai.api.collect_resources", return_value=resources):
            discover.return_value.to_dict.return_value = system
            status, _headers, body = self.get("/v1/system")
            self.assertEqual(status, 200)
            self.assertEqual(json.loads(body), system)
            status, _headers, body = self.get("/v1/resources")
            self.assertEqual(status, 200)
            self.assertEqual(json.loads(body), resources)
        discover.assert_called_once()

    def test_hardware_routes_preserve_host_and_origin_checks(self):
        for route in ("/v1/system", "/v1/resources"):
            for headers in ({"Origin": "https://example.invalid"},
                            {"Host": "example.invalid"}):
                with self.subTest(route=route, headers=headers):
                    status, _response_headers, _body = self.get(route, headers)
                    self.assertEqual(status, 403)

    def test_managed_catalog_cannot_dispatch_via_public_api(self):
        with patch("openhybridai.api.create_runtime") as client, \
                patch("openhybridai.lifecycle.LlamaServerManager.start") as start:
            self.assertEqual(self.request({"runtime": "llama-amd",
                                           "model": "test:tag", "prompt": "hi"}), 400)
            client.assert_not_called()
            start.assert_not_called()

    def test_remote_provider_rejected_before_runtime(self):
        with patch("openhybridai.api.create_runtime") as client:
            self.assertEqual(self.request({"model": "test:tag", "prompt": "hi",
                                           "provider": "cloud"}), 403)
            client.assert_not_called()

    def test_origin_and_host_rejected(self):
        for extra in ({"Origin": "https://example.com"}, {"Host": "example.com"}):
            self.assertEqual(self.request({"model": "test:tag", "prompt": "hi"},
                                          {"Content-Type": "application/json", **extra}), 403)

    def test_non_json_and_extra_fields_rejected(self):
        self.assertEqual(self.request({"model": "test:tag", "prompt": "hi"},
                                      {"Content-Type": "text/plain"}), 400)
        self.assertEqual(self.request({"model": "test:tag", "prompt": "hi",
                                       "stream": True}), 400)


    def test_named_runtime_selection(self):
        with patch("openhybridai.api.create_runtime") as client:
            client.return_value.generate.return_value = "hello"
            client.return_value.validation_key = "runtime:ollama:http://127.0.0.1:11435:0.40.19"
            self.assertEqual(self.request({"runtime": "amd", "model": "amd:tag", "prompt": "hi"}), 200)
            client.assert_called_once_with(base_url="http://127.0.0.1:11435", allowed_models=["amd:tag"])
            client.return_value.generate.assert_called_once_with("amd:tag", "hi")

    def test_default_runtime_selection(self):
        with patch("openhybridai.api.create_runtime") as client:
            client.return_value.generate.return_value = "hello"
            client.return_value.validation_key = "runtime:ollama:http://127.0.0.1:11434:0.40.19"
            self.assertEqual(self.request({"model": "test:tag", "prompt": "hi"}), 200)
            client.assert_called_once_with(base_url="http://127.0.0.1:11434", allowed_models=["test:tag"])

    def test_invalid_runtime_never_dispatches(self):
        with patch("openhybridai.api.create_runtime") as client:
            for name in ("missing", "http://example.com", None, []):
                self.assertEqual(self.request({"runtime": name, "model": "test:tag", "prompt": "hi"}), 400)
            client.assert_not_called()


    def test_unavailable_runtime_does_not_fall_back(self):
        with patch("openhybridai.api.create_runtime") as client:
            client.return_value.generate.side_effect = RuntimeAdapterError("unavailable")
            self.assertEqual(self.request({"runtime": "amd", "model": "amd:tag", "prompt": "hi"}), 503)
            client.assert_called_once_with(base_url="http://127.0.0.1:11435", allowed_models=["amd:tag"])

    def test_named_status_route(self):
        with patch("openhybridai.api.create_runtime") as client:
            client.return_value.status.return_value = {"state": "available"}
            conn = http.client.HTTPConnection("127.0.0.1", self.server.server_port, timeout=3)
            try:
                conn.request("GET", "/v1/runtimes/ollama/amd")
                with conn.getresponse() as response:
                    self.assertEqual(response.status, 200)
                    result = json.loads(response.read())
                self.assertEqual(result["runtime"], "amd")
                self.assertEqual(result["base_url"], "http://127.0.0.1:11435")
                client.assert_called_once_with(base_url="http://127.0.0.1:11435", allowed_models=["amd:tag"])
            finally:
                conn.close()


    def test_residency_default_and_named_runtime(self):
        for path, name, port, allowed in (
                ("/v1/residency", "nvidia", 11434, ["test:tag"]),
                ("/v1/residency/amd", "amd", 11435, ["amd:tag"])):
            with patch("openhybridai.api.create_runtime") as client:
                client.return_value.residency.return_value = {
                    "state": "available", "reported_model_count": 0,
                    "omitted_model_count": 0, "models": [], "total_reported_vram_bytes": 0}
                conn = http.client.HTTPConnection("127.0.0.1", self.server.server_port, timeout=3)
                try:
                    conn.request("GET", path)
                    with conn.getresponse() as response:
                        self.assertEqual(response.status, 200)
                        result = json.loads(response.read())
                    self.assertEqual(result["runtime"], name)
                    self.assertEqual(result["models"], [])
                    client.assert_called_once_with(
                        base_url=f"http://127.0.0.1:{port}", allowed_models=allowed)
                    client.return_value.residency.assert_called_once_with()
                    client.return_value.generate.assert_not_called()
                finally:
                    conn.close()

    def test_residency_failure_is_unknown_not_empty(self):
        with patch("openhybridai.api.create_runtime") as client:
            client.return_value.residency.side_effect = OllamaError("private backend failure")
            conn = http.client.HTTPConnection("127.0.0.1", self.server.server_port, timeout=3)
            try:
                conn.request("GET", "/v1/residency/amd")
                with conn.getresponse() as response:
                    self.assertEqual(response.status, 503)
                    result = json.loads(response.read())
                self.assertEqual(result["state"], "unavailable")
                self.assertIsNone(result["models"])
                self.assertIsNone(result["total_reported_vram_bytes"])
                self.assertNotIn("private backend failure", json.dumps(result))
                client.return_value.generate.assert_not_called()
            finally:
                conn.close()

    def test_residency_unknown_runtime_no_backend(self):
        with patch("openhybridai.api.create_runtime") as client:
            conn = http.client.HTTPConnection("127.0.0.1", self.server.server_port, timeout=3)
            try:
                conn.request("GET", "/v1/residency/missing")
                with conn.getresponse() as response:
                    self.assertEqual(response.status, 404)
                    response.read()
                client.assert_not_called()
            finally:
                conn.close()

    def test_explicit_keep_alive_forwarded(self):
        with patch("openhybridai.api.create_runtime") as client:
            client.return_value.generate.return_value = "hello"
            client.return_value.validation_key = "runtime:ollama:http://127.0.0.1:11435:0.40.19"
            self.assertEqual(self.request({"runtime": "amd", "model": "amd:tag",
                                           "prompt": "hi", "keep_alive_seconds": 30}), 200)
            client.return_value.generate.assert_called_once_with("amd:tag", "hi", keep_alive_seconds=30)

    def test_invalid_keep_alive_rejected_before_backend(self):
        with patch("openhybridai.api.create_runtime") as client:
            for value in (None, 0, -1, 301, True, False, 10.0, "10", [], {}):
                with self.subTest(value=value):
                    self.assertEqual(self.request({"model": "test:tag", "prompt": "hi",
                                                   "keep_alive_seconds": value}), 400)
            client.assert_not_called()

    def test_resources_endpoint(self):
        with patch("openhybridai.api.collect_resources", return_value={"gpus": []}) as collect:
            conn = http.client.HTTPConnection("127.0.0.1", self.server.server_port, timeout=3)
            try:
                conn.request("GET", "/v1/resources")
                with conn.getresponse() as response:
                    self.assertEqual(response.status, 200)
                    self.assertEqual(json.loads(response.read()), {"gpus": []})
                collect.assert_called_once_with()
            finally:
                conn.close()


    def test_auto_route_opt_in_and_no_fallback(self):
        with patch("openhybridai.api.route_local", return_value="amd") as route, \
             patch("openhybridai.api.create_runtime") as client:
            client.return_value.generate.return_value = "hello"
            client.return_value.validation_key = "runtime:ollama:http://127.0.0.1:11435:0.40.19"
            self.assertEqual(self.request({"auto_route": True, "model": "amd:tag", "prompt": "hi",
                                           "priority": "background"}), 200)
            route.assert_called_once()
            client.assert_called_once_with(base_url="http://127.0.0.1:11435", allowed_models=["amd:tag"])
        with patch("openhybridai.api.route_local", side_effect=ValueError("No eligible runtime.")), \
             patch("openhybridai.api.create_runtime") as client:
            self.assertEqual(self.request({"auto_route": True, "model": "amd:tag", "prompt": "hi"}), 503)
            client.assert_not_called()

    def test_invalid_routing_or_priority_rejected(self):
        with patch("openhybridai.api.route_local") as route:
            for fields in ({"auto_route": True, "runtime": "amd"}, {"auto_route": 1},
                           {"priority": []}, {"priority": "urgent"}):
                self.assertEqual(self.request({"model": "amd:tag", "prompt": "hi", **fields}), 400)
            route.assert_not_called()


    def test_scheduler_status_and_slot_released_after_failure(self):
        with patch("openhybridai.api.route_local", return_value="amd"), \
             patch("openhybridai.api.create_runtime") as client:
            client.return_value.generate.side_effect = OllamaError("unavailable")
            self.assertEqual(self.request({"auto_route": True, "model": "amd:tag", "prompt": "hi"}), 503)
            client.assert_called_once_with(base_url="http://127.0.0.1:11435", allowed_models=["amd:tag"])
        conn = http.client.HTTPConnection("127.0.0.1", self.server.server_port, timeout=3)
        try:
            conn.request("GET", "/v1/scheduler")
            with conn.getresponse() as response:
                self.assertEqual(response.status, 200)
                status = json.loads(response.read())
            self.assertEqual((status["active"], status["pending"]), (0, 0))
        finally:
            conn.close()

    def test_resident_preference_requires_boolean_auto_and_adaptive_guard(self):
        with patch("openhybridai.api.route_resident") as route, \
             patch("openhybridai.api.create_runtime") as client:
            for fields in ({"prefer_resident": 1}, {"prefer_resident": True},
                           {"auto_route": True, "prefer_resident": True},
                           {"auto_route": True, "prefer_resident": None}):
                self.assertEqual(self.request({"model": "test:tag", "prompt": "hi", **fields}), 400)
            route.assert_not_called()
            client.assert_not_called()

    def test_metrics_opt_in_and_default_response_compatibility(self):
        with patch("openhybridai.api.create_runtime") as factory:
            client = factory.return_value
            client.generate.return_value = "hello"
            client.validation_key = "runtime:ollama:http://127.0.0.1:11434:0.40.19"
            client.last_metrics = {"source": "ollama", "generated_tokens": 12}
            for enabled in (False, True):
                conn = http.client.HTTPConnection("127.0.0.1", self.server.server_port, timeout=3)
                try:
                    conn.request("POST", "/v1/inference", json.dumps({
                        "model": "test:tag", "prompt": "hi", "include_metrics": enabled}),
                        {"Content-Type": "application/json"})
                    with conn.getresponse() as response:
                        self.assertEqual(response.status, 200)
                        body = json.loads(response.read())
                    self.assertEqual(body["response"], "hello")
                    if enabled:
                        self.assertEqual(body["metrics"], {"backend": client.last_metrics})
                    else:
                        self.assertNotIn("metrics", body)
                finally:
                    conn.close()

    def test_invalid_metrics_flag_rejected_before_backend(self):
        with patch("openhybridai.api.create_runtime") as client:
            for value in (None, 1, "true", [], {}):
                self.assertEqual(self.request({"model": "test:tag", "prompt": "hi",
                                               "include_metrics": value}), 400)
            client.assert_not_called()
