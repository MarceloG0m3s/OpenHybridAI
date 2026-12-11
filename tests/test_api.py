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

_BOLT_MODEL = "nemotron-3.5-bolt:e4b-q4_K_M"


class LocalAPITests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        root = Path(self.temp.name)
        paths = StoragePaths(root / "config", root / "state", root / "assets")
        paths.config_dir.mkdir()
        self.config_path = paths.config_dir / "config.json"
        self.config_path.write_text(json.dumps({"ollama": {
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

    def post(self, path, payload, headers=None):
        conn = http.client.HTTPConnection("127.0.0.1", self.server.server_port, timeout=3)
        try:
            conn.request("POST", path, json.dumps(payload),
                         headers=headers or {"Content-Type": "application/json"})
            with conn.getresponse() as response:
                return response.status, response.read()
        finally:
            conn.close()

    def request(self, payload, headers=None):
        status, _body = self.post("/v1/inference", payload, headers)
        return status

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

    def test_curated_model_catalog_is_a_same_origin_read_only_route(self):
        expected = {"models": [{"alias": "qwen3:1.7b-q4_K_M"}]}
        with patch("openhybridai.api.catalog_models", return_value=expected) as catalog:
            status, _headers, body = self.get("/v1/models/catalog")
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(body), expected)
        catalog.assert_called_once()

    def test_analysis_requires_exact_confirmation_and_same_origin(self):
        with patch('openhybridai.api.catalog_models') as analyze:
            self.assertEqual(self.post('/v1/models/analyze', {'confirmed': False})[0], 403)
            self.assertEqual(self.post('/v1/models/analyze', {'confirmed': 1})[0], 403)
            self.assertEqual(self.post('/v1/models/analyze', {'confirmed': True, 'extra': 1})[0], 400)
            self.assertEqual(self.post('/v1/models/analyze', {'confirmed': True},
                {'Content-Type': 'application/json', 'Origin': 'https://example.invalid'})[0], 403)
            self.assertEqual(self.get('/v1/models/analyze')[0], 404)
            analyze.assert_not_called()

    def test_confirmed_analysis_is_read_only_and_not_saved(self):
        with patch('openhybridai.api.catalog_models', return_value={'analysis_performed': True}) as analyze, \
                patch.object(self.server.model_pull_manager, 'start') as pull:
            status, body = self.post('/v1/models/analyze', {'confirmed': True})
        self.assertEqual(status, 200)
        self.assertTrue(json.loads(body)['analysis_performed'])
        self.assertEqual(analyze.call_args.kwargs, {'analyze': True})
        pull.assert_not_called()

    def test_model_download_requires_exact_curated_request_and_confirmation(self):
        with patch.object(self.server.model_pull_manager, "start") as start:
            self.assertEqual(self.post("/v1/models/download", {
                "runtime": "amd", "model": "arbitrary:tag", "confirmed": True
            })[0], 400)
            self.assertEqual(self.post("/v1/models/download", {
                "runtime": "amd", "model": "qwen3:1.7b-q4_K_M", "confirmed": False
            })[0], 403)
            start.assert_not_called()

    def test_confirmed_model_download_queues_only_for_available_runtime(self):
        job = {"id": "a" * 32, "runtime": "amd", "model": "qwen3:1.7b-q4_K_M",
               "state": "starting", "percent": None}
        with patch("openhybridai.api.probe_runtimes", return_value={
            "amd": {"state": "available"}, "nvidia": {"state": "unavailable"},
        }), patch.object(self.server.model_pull_manager, "start", return_value=job) as start:
            status, body = self.post("/v1/models/download", {
                "runtime": "amd", "model": "qwen3:1.7b-q4_K_M", "confirmed": True
            })
        self.assertEqual(status, 202)
        self.assertEqual(json.loads(body), job)
        self.assertEqual(start.call_args.args[0:2], ("amd", "qwen3:1.7b-q4_K_M"))

    def test_model_download_refuses_unavailable_runtime_without_starting_pull(self):
        with patch("openhybridai.api.probe_runtimes", return_value={
            "amd": {"state": "unavailable"},
        }), patch.object(self.server.model_pull_manager, "start") as start:
            status, _body = self.post("/v1/models/download", {
                "runtime": "amd", "model": "qwen3:1.7b-q4_K_M", "confirmed": True
            })
        self.assertEqual(status, 503)
        start.assert_not_called()

    def test_model_download_status_rejects_unknown_jobs(self):
        status, _headers, _body = self.get(f"/v1/models/download/{'f' * 32}")
        self.assertEqual(status, 404)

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

    def test_bolt_is_limited_to_explicit_amd_with_bounded_generation_options(self):
        config = json.loads(self.config_path.read_text())
        config["ollama"]["runtimes"]["amd"]["allowed_models"].append(_BOLT_MODEL)
        self.config_path.write_text(json.dumps(config))
        with patch("openhybridai.api.create_runtime") as client:
            client.return_value.generate.return_value = "hello"
            client.return_value.validation_key = "runtime:ollama:http://127.0.0.1:11435:0.40.19"
            self.assertEqual(self.request({"runtime": "amd", "model": _BOLT_MODEL,
                                           "prompt": "hi"}), 200)
            client.return_value.generate.assert_called_once_with(
                _BOLT_MODEL, "hi", num_ctx=8192, num_predict=512)

        with patch("openhybridai.api.create_runtime") as client:
            self.assertEqual(self.request({"runtime": "nvidia", "model": _BOLT_MODEL,
                                           "prompt": "hi"}), 403)
            self.assertEqual(self.request({"auto_route": True, "model": _BOLT_MODEL,
                                           "prompt": "hi"}), 403)
            client.assert_not_called()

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

    def test_nvidia_settings_reports_only_configured_state(self):
        with patch("openhybridai.api.nvidia_api_configured", return_value=True):
            status, _headers, body = self.get("/v1/settings/nvidia")
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(body), {"configured": True})
        self.assertNotIn("nvapi-", body.decode())

    def test_nvidia_key_save_returns_only_configured_state(self):
        key = "nvapi-test-key"
        with patch("openhybridai.api.save_nvidia_api_key") as save, \
             patch("openhybridai.api.nvidia_api_configured", return_value=True):
            status, body = self.post("/v1/settings/nvidia", {"api_key": key})
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(body), {"configured": True})
        self.assertNotIn(key.encode(), body)
        save.assert_called_once_with(key)

    def test_nvidia_chat_requires_confirmation_before_remote_dispatch(self):
        with patch("openhybridai.api.generate_nvidia") as generate, \
             patch("openhybridai.api.create_runtime") as local:
            status, body = self.post("/v1/nvidia/chat", {
                "prompt": "hello", "confirmed": False})
        self.assertEqual(status, 403)
        self.assertIn("confirmation", json.loads(body)["error"].lower())
        generate.assert_not_called()
        local.assert_not_called()

    def test_confirmed_nvidia_chat_uses_only_nvidia_provider(self):
        with patch("openhybridai.api.nvidia_api_configured", return_value=True), \
             patch("openhybridai.api.generate_nvidia", return_value="answer") as generate, \
             patch("openhybridai.api.create_runtime") as local:
            status, body = self.post("/v1/nvidia/chat", {
                "prompt": "hello", "confirmed": True})
        self.assertEqual(status, 200)
        response = json.loads(body)
        self.assertEqual(response["provider"], "nvidia-api")
        self.assertEqual(response["response"], "answer")
        generate.assert_called_once_with("hello")
        local.assert_not_called()

    def test_nvidia_chat_without_key_fails_without_local_fallback(self):
        with patch("openhybridai.api.nvidia_api_configured", return_value=False), \
             patch("openhybridai.api.generate_nvidia") as generate, \
             patch("openhybridai.api.create_runtime") as local:
            status, body = self.post("/v1/nvidia/chat", {
                "prompt": "hello", "confirmed": True})
        self.assertEqual(status, 503)
        self.assertNotIn("hello", body.decode())
        generate.assert_not_called()
        local.assert_not_called()

    def test_nvidia_chat_rejects_extra_fields_and_foreign_origin(self):
        payload = {"prompt": "hello", "confirmed": True, "history": []}
        self.assertEqual(self.post("/v1/nvidia/chat", payload)[0], 400)
        status, _body = self.post("/v1/nvidia/chat", {"prompt": "hello", "confirmed": True},
                                  {"Content-Type": "application/json",
                                   "Origin": "https://example.invalid"})
        self.assertEqual(status, 403)

    def test_browser_same_origin_post_is_allowed(self):
        origin = f"http://127.0.0.1:{self.server.server_port}"
        with patch("openhybridai.api.nvidia_api_configured", return_value=True), \
             patch("openhybridai.api.generate_nvidia", return_value="answer"):
            status, _body = self.post("/v1/nvidia/chat", {
                "prompt": "hello", "confirmed": True},
                {"Content-Type": "application/json", "Origin": origin})
        self.assertEqual(status, 200)

    def test_legacy_model_pull_routes_remain_unavailable(self):
        self.assertEqual(self.get("/v1/models/pulls/" + "a" * 32)[0], 404)
        self.assertEqual(self.post("/v1/models/pulls", {"runtime": "amd",
                                                        "model": "qwen3:1.7b-q4_K_M",
                                                        "confirmed": True})[0], 404)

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
