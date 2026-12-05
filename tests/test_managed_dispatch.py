import contextlib
import io
import http.client
import json
import socket
import tempfile
import threading
import unittest
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch, Mock
from openhybridai.api import make_server
from openhybridai.cli import main
from openhybridai.config import load_config
from openhybridai.managed_dispatch import ManagedDispatch, verify_device, guard_configuration
from openhybridai.runtime_contract import DispatchRefused, RuntimeAdapterError
from openhybridai.storage import StoragePaths
from openhybridai.state import StateStore

MIB = 1024 * 1024
UUID = "GPU-12345678-abcd-abcd-abcd-123456789abc"
EMPTY = {"state": "available", "reported_model_count": 0,
         "omitted_model_count": 0, "models": [], "total_reported_vram_bytes": 0}


class FakeManager:
    def __init__(self, fail=None):
        self.state = "stopped"
        self.container_name = None
        self.fail = fail
        self.starts = 0
        self.generations = 0
        self.stops = 0

    def start(self, *, before_start):
        self.container_name = "ohai-test"
        self.state = "starting"
        before_start()
        self.starts += 1
        self.state = "ready"

    def generate(self, prompt, *, before_send):
        before_send()
        self.generations += 1
        if self.fail == "generation":
            raise RuntimeAdapterError("private backend failure")
        return "answer"

    def stop(self):
        self.stops += 1
        if self.fail == "cleanup":
            self.state = "cleanup_failed"
            raise RuntimeAdapterError("private cleanup failure")
        self.container_name = None
        self.state = "stopped"


class ManagedDispatchTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name).resolve()
        self.paths = StoragePaths(root / "config", root / "state", root / "assets")
        self.paths.config_dir.mkdir()
        self.data = {
            "ollama": {"default_runtime": "nvidia", "runtimes": {
                "nvidia": {"base_url": "127.0.0.1:11434", "allowed_models": ["qwen:4b"]},
                "amd": {"base_url": "127.0.0.1:11435", "allowed_models": ["qwen:4b"]}}},
            "routing": {"gpu_pci_addresses": {"nvidia": "0000:04:00.0", "amd": "0000:2d:00.0"}},
            "desktop_guard": {"enabled": True, "adaptive_enabled": True,
                              "desktop_gpu_pci_address": "0000:2d:00.0"},
            "managed_runtimes": {"llama-amd": {
                "engine": "llama.cpp", "backend": "vulkan", "device": "0000:2d:00.0",
                "gpu_pci_address": "0000:2d:00.0", "image_id": "a" * 64,
                "model_file": str(self.paths.assets_dir / "model.gguf"),
                "model_sha256": "b" * 64, "model_alias": "qwen:4b",
                "expected_build": "b12843-918fe468d"}},
            "managed_execution": {"enabled": True, "startup_budgets": {
                "llama-amd": {"ram_mib": 3072, "vram_mib": 4096}}},
        }
        self.config = self.load(self.data)
        self.fake = FakeManager()
        self.guard = Mock()
        self.guard.check.side_effect = lambda *a: ([], {
            "fresh_started_monotonic": 10, "observation_epoch": 0,
            "fresh_metrics": {"memory": {"total_bytes": 16000*MIB, "available_bytes": 10000*MIB},
                              "target_gpu": {"vram_total_bytes": 16000*MIB,
                                             "vram_used_bytes": 1000*MIB,
                                             "utilization_percent": 0}}})
        self.guard.commit_decision.return_value = []
        self.store = Mock()
        self.dispatch = ManagedDispatch(self.config, self.paths, self.guard, self.store)
        self.command = self.enterContext(patch("openhybridai.managed_dispatch._command",
            side_effect=lambda *a: (self.fake.container_name + "\n") if self.fake.container_name else ""))
        self.device = self.enterContext(patch("openhybridai.managed_dispatch.verify_device"))
        self.factory = self.enterContext(patch("openhybridai.managed_dispatch.create_managed_runtime",
                                               return_value=self.fake))
        self.ollama = self.enterContext(patch("openhybridai.managed_dispatch.create_runtime"))
        self.ollama.return_value.residency.return_value = EMPTY
        self.enterContext(patch.dict("os.environ", {"XDG_RUNTIME_DIR": str(root)}))

    def load(self, data):
        (self.paths.config_dir / "config.json").write_text(json.dumps(data))
        return load_config(self.paths)

    def run_managed(self):
        return self.dispatch.run("llama-amd", "qwen:4b", "test", "foreground")

    def test_opt_in_requires_guard_sequential_and_complete_budgets(self):
        for settings in ({"enabled": True}, {"enabled": True, "startup_budgets": {}},
                         {"enabled": "yes"}, {"enabled": True, "startup_budgets": {
                             "llama-amd": {"ram_mib": True, "vram_mib": 4096}}}):
            with self.subTest(settings=settings), self.assertRaises(ValueError):
                self.load({**self.data, "managed_execution": settings})
        with self.assertRaises(ValueError):
            self.load({**self.data, "desktop_guard": {"enabled": False}})
        with self.assertRaises(ValueError):
            self.load({**self.data, "concurrency": {"enabled": True, "runtime_budgets": {
                name: {"ram_mib": 1, "vram_mib": 1} for name in ("nvidia", "amd")}}})
        default = self.load({k: v for k, v in self.data.items() if k != "managed_execution"})
        self.assertFalse(default["managed_execution"]["enabled"])

    def test_guard_view_keeps_aliases_separate_from_ollama_router(self):
        view = guard_configuration(self.config)
        self.assertEqual(view["routing"]["gpu_pci_addresses"]["llama-amd"], "0000:2d:00.0")
        self.assertNotIn("llama-amd", self.config["runtimes"])
        self.assertNotIn("llama-amd", self.config["routing"]["gpu_pci_addresses"])

    def test_success_has_three_fresh_authorizations_and_cleanup(self):
        self.assertEqual(self.run_managed(), "answer")
        self.assertEqual((self.fake.starts, self.fake.generations, self.fake.stops), (1, 1, 1))
        self.assertEqual(self.guard.check.call_count, 3)
        self.assertEqual(self.guard.commit_decision.call_count, 3)
        self.assertEqual(self.ollama.return_value.residency.call_count, 6)
        self.assertEqual(self.device.call_count, 3)
        self.assertFalse(self.dispatch.uncertain.is_set())

    def test_orphan_and_nonempty_ollama_block_before_construction(self):
        self.command.side_effect = None
        self.command.return_value = "orphan\n"
        with self.assertRaises(DispatchRefused):
            self.run_managed()
        self.command.return_value = ""
        self.ollama.return_value.residency.return_value = {**EMPTY, "state": "partial"}
        with self.assertRaises(DispatchRefused):
            self.run_managed()
        self.factory.assert_not_called()

    def test_startup_budget_and_busy_target_refuse(self):
        self.guard.check.side_effect = None
        self.guard.check.return_value = ([], {"fresh_metrics": {
            "memory": {"total_bytes": 16000*MIB, "available_bytes": 3000*MIB},
            "target_gpu": {"vram_total_bytes": 16000*MIB,
                           "vram_used_bytes": 14000*MIB, "utilization_percent": 50}}})
        with self.assertRaises(DispatchRefused) as error:
            self.run_managed()
        self.assertIn("managed_startup_ram_low_or_unknown", error.exception.reasons)
        self.assertIn("managed_startup_vram_low_or_unknown", error.exception.reasons)
        self.assertIn("managed_startup_gpu_busy_or_unknown", error.exception.reasons)
        self.factory.assert_not_called()

    def test_second_startup_check_refused_and_cleaned(self):
        self.guard.commit_decision.side_effect = [[], ["fresh_telemetry_expired"]]
        with self.assertRaises(DispatchRefused):
            self.run_managed()
        self.assertEqual((self.fake.starts, self.fake.generations, self.fake.stops), (0, 0, 1))
        self.assertFalse(self.dispatch.uncertain.is_set())

    def test_generation_check_refused_and_cleaned(self):
        self.guard.commit_decision.side_effect = [[], [], ["telemetry_unavailable"]]
        with self.assertRaises(DispatchRefused):
            self.run_managed()
        self.assertEqual((self.fake.starts, self.fake.generations, self.fake.stops), (1, 0, 1))

    def test_generation_error_cleanup_and_no_retry(self):
        self.fake.fail = "generation"
        with self.assertRaises(RuntimeAdapterError):
            self.run_managed()
        self.assertEqual((self.fake.starts, self.fake.generations, self.fake.stops), (1, 1, 1))
        self.assertFalse(self.dispatch.uncertain.is_set())

    def test_cleanup_failure_latches_all_future_work(self):
        self.fake.fail = "cleanup"
        with self.assertRaises(RuntimeAdapterError):
            self.run_managed()
        self.assertTrue(self.dispatch.uncertain.is_set())
        self.assertIs(self.dispatch.failed_manager, self.fake)
        with self.assertRaises(DispatchRefused):
            self.dispatch.require_clear()
        with self.assertRaises(DispatchRefused):
            self.run_managed()
        self.assertEqual(self.fake.starts, 1)

    def test_cuda_uuid_pci_matching_and_mismatch(self):
        # Undo the dispatch-level mock by using the imported real function.
        settings = {"backend": "cuda", "device": UUID, "gpu_pci_address": "0000:04:00.0"}
        with patch("pathlib.Path.read_text", return_value="0x10de\n"), \
                patch("pathlib.Path.resolve", return_value=Path("/drivers/nvidia")):
            self.command.side_effect = None
            self.command.return_value = UUID + ", 00000000:04:00.0\n"
            verify_device(settings)
            self.command.return_value = UUID + ", 00000000:05:00.0\n"
            with self.assertRaises(DispatchRefused):
                verify_device(settings)

    def test_vulkan_vendor_driver_mismatch(self):
        settings = self.config["managed_runtimes"]["llama-amd"]
        with patch("pathlib.Path.read_text", return_value="0x1002"), \
                patch("pathlib.Path.resolve", return_value=Path("/drivers/amdgpu")):
            verify_device(settings)
        with patch("pathlib.Path.read_text", return_value="0x10de"), \
                patch("pathlib.Path.resolve", return_value=Path("/drivers/amdgpu")):
            with self.assertRaises(DispatchRefused):
                verify_device(settings)

    def start_api(self):
        gpu = {"status": "available", "temperature_c": 45, "hotspot_c": 50,
               "memory_temperature_c": 50, "vram_total_bytes": 16000*MIB,
               "vram_used_bytes": 1000*MIB, "utilization_percent": 0}
        snapshot = {"memory": {"total_bytes": 16000*MIB, "available_bytes": 10000*MIB,
                               "swap_total_bytes": 0, "swap_used_bytes": 0},
                    "cpu": {"utilization_percent": 1}, "gpus": [
                        {**gpu, "pci_address": address} for address in ("0000:04:00.0", "0000:2d:00.0")]}
        self.enterContext(patch("openhybridai.api.collect_resources", return_value=snapshot))
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]
        with patch("openhybridai.api.StoragePaths.from_environment", return_value=self.paths):
            server = make_server(port)
        self.server = server
        self.addCleanup(server.server_close)
        worker = threading.Thread(target=server.serve_forever, daemon=True)
        worker.start()
        self.addCleanup(server.shutdown)
        self.port = port

    def request(self, route="/v1/inference", **payload):
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        try:
            conn.request("POST" if payload else "GET", route,
                         json.dumps(payload) if payload else None,
                         headers={"Content-Type": "application/json"})
            with conn.getresponse() as response:
                return response.status, json.loads(response.read())
        finally:
            conn.close()

    def test_api_explicit_dispatch_rejects_options_and_preserves_auto_registry(self):
        self.start_api()
        with patch("openhybridai.api.create_runtime") as ollama:
            for fields, status in (({"keep_alive_seconds": 10}, 400), ({"model": "bad:tag"}, 403),
                                   ({"auto_route": True}, 400)):
                code, _ = self.request(**{"runtime": "llama-amd", "model": "qwen:4b",
                                         "prompt": "test", **fields})
                self.assertEqual(code, status)
            self.factory.assert_not_called()
            code, body = self.request(runtime="llama-amd", model="qwen:4b", prompt="test")
            self.assertEqual((code, body["response"]), (200, "answer"))
            ollama.assert_not_called()
        self.assertEqual(self.request("/v1/residency/llama-amd")[0], 404)
        self.assertEqual(self.request("/v1/scheduler")[1]["active"], 0)

    def test_api_cleanup_failure_blocks_ollama_and_managed(self):
        self.start_api()
        self.fake.fail = "cleanup"
        self.assertEqual(self.request(runtime="llama-amd", model="qwen:4b", prompt="test")[0], 503)
        self.assertTrue(self.request("/v1/scheduler")[1]["execution_state_uncertain"])
        with patch("openhybridai.api.create_runtime") as ollama:
            for name in ("amd", "llama-amd"):
                self.assertEqual(self.request(runtime=name, model="qwen:4b", prompt="test")[0], 503)
            ollama.assert_not_called()
        self.assertEqual(self.fake.starts, 1)

    def test_api_shared_slot_serializes_ollama_behind_managed(self):
        self.start_api()
        active, release, ollama_started = threading.Event(), threading.Event(), threading.Event()
        original = self.fake.generate
        def generate(prompt, *, before_send):
            active.set()
            if not release.wait(5):
                raise RuntimeAdapterError("test timed out")
            return original(prompt, before_send=before_send)
        self.fake.generate = generate
        results = {}
        def call(name):
            results[name] = self.request(runtime=name, model="qwen:4b", prompt="test")[0]
        with patch("openhybridai.api.create_runtime") as ollama:
            def ollama_generate(model, prompt, *, before_send):
                before_send()
                ollama_started.set()
                return "ollama answer"
            ollama.return_value.generate.side_effect = ollama_generate
            ollama.return_value.validation_key = "test-key"
            first = threading.Thread(target=call, args=("llama-amd",))
            second = threading.Thread(target=call, args=("amd",))
            first.start()
            try:
                self.assertTrue(active.wait(3))
                second.start()
                self.assertFalse(ollama_started.wait(0.2))
                self.assertEqual(self.request("/v1/scheduler")[1]["active"], 1)
            finally:
                release.set()
                first.join(7)
                if second.ident is not None:
                    second.join(7)
            self.assertEqual(results, {"llama-amd": 200, "amd": 200})
            self.assertTrue(ollama_started.is_set())

    def test_cli_direct_generation_refused_in_managed_mode(self):
        with patch("openhybridai.cli.StoragePaths.from_environment", return_value=self.paths), \
                patch("openhybridai.cli.create_runtime") as client, \
                contextlib.redirect_stderr(io.StringIO()) as stderr:
            self.assertEqual(main(["ollama", "run", "--model", "qwen:4b", "--prompt", "test"]), 1)
            self.assertIn("sequential API", stderr.getvalue())
            client.assert_not_called()

    def test_ollama_post_dispatch_failure_latches_managed_mode(self):
        self.start_api()
        with patch("openhybridai.api.create_runtime") as ollama:
            def fail(model, prompt, *, before_send):
                before_send()
                raise RuntimeAdapterError("uncertain")
            ollama.return_value.generate.side_effect = fail
            self.assertEqual(self.request(runtime="amd", model="qwen:4b", prompt="test")[0], 503)
        self.assertTrue(self.request("/v1/scheduler")[1]["execution_state_uncertain"])
        self.assertEqual(self.request(runtime="llama-amd", model="qwen:4b", prompt="test")[0], 503)
        self.factory.assert_not_called()

    def test_managed_metrics_only_after_successful_cleanup(self):
        self.fake.last_metrics = {"source": "llama.cpp", "generated_tokens": 20}
        answer, report = self.dispatch.run("llama-amd", "qwen:4b", "test", "foreground",
                                           include_metrics=True)
        self.assertEqual(answer, "answer")
        self.assertEqual(report["backend"], self.fake.last_metrics)
        for key in ("managed_startup_ms", "managed_generation_ms", "managed_cleanup_ms"):
            self.assertGreaterEqual(report[key], 0)
        self.assertEqual(self.fake.state, "stopped")
        self.assertFalse(self.dispatch.uncertain.is_set())

    def test_metrics_cleanup_failure_still_refuses(self):
        self.fake.fail = "cleanup"
        with self.assertRaises(RuntimeAdapterError):
            self.dispatch.run("llama-amd", "qwen:4b", "test", "foreground", include_metrics=True)
        self.assertTrue(self.dispatch.uncertain.is_set())

    def test_api_managed_metrics_opt_in(self):
        self.fake.last_metrics = {"source": "llama.cpp", "generated_tokens": 10}
        self.start_api()
        status, result = self.request(runtime="llama-amd", model="qwen:4b",
                                      prompt="test", include_metrics=True)
        self.assertEqual(status, 200)
        self.assertEqual(result["metrics"]["backend"], self.fake.last_metrics)
        self.assertGreaterEqual(result["metrics"]["managed_cleanup_ms"], 0)
        self.assertEqual(self.fake.state, "stopped")

    def mixed_data(self):
        return {**self.data, "concurrency": {"enabled": True, "runtime_budgets": {
            name: {"ram_mib": 3072, "vram_mib": 4096} for name in ("nvidia", "amd")}},
            "managed_execution": {**self.data["managed_execution"], "mixed_concurrency": True}}

    def start_mixed_api(self):
        self.config = self.load(self.mixed_data())
        StateStore(self.paths.state_dir / "openhybridai.sqlite3").record_event(
            "backend_validation", "completed", details={"backend": "test-key"})
        self.start_api()

    def mixed_ollama(self, client):
        client.validation_key = "test-key"
        client.status.return_value = {"state": "available",
                                      "authorized_models": ["qwen:4b"],
                                      "validation_key": "test-key"}

    def test_mixed_opt_in_is_explicit_and_requires_both_modes(self):
        cfg = self.load(self.mixed_data())
        self.assertTrue(cfg["managed_execution"]["mixed_concurrency"])
        self.assertTrue(cfg["concurrency"]["enabled"])
        self.assertFalse(self.config["managed_execution"]["mixed_concurrency"])
        for overrides in ({"enabled": False}, {"mixed_concurrency": 1},
                          {"mixed_concurrency": False}):
            data = self.mixed_data()
            data["managed_execution"].update(overrides)
            with self.subTest(overrides=overrides), self.assertRaises(ValueError):
                self.load(data)
        data = self.mixed_data()
        data["concurrency"]["enabled"] = False
        with self.assertRaises(ValueError):
            self.load(data)

    def test_mixed_api_opposite_gpu_overlap_and_cleanup(self):
        self.start_mixed_api()
        managed_active = threading.Event()
        ollama_active = threading.Event()
        release = threading.Event()
        def managed_generate(prompt, *, before_send):
            before_send()
            managed_active.set()
            if not release.wait(5):
                raise RuntimeAdapterError("test synchronization timeout")
            return "managed answer"
        self.fake.generate = managed_generate
        def call(name):
            return self.request(runtime=name, model="qwen:4b", prompt="test")
        with patch("openhybridai.api.create_runtime") as factory:
            client = factory.return_value
            self.mixed_ollama(client)
            def generate(model, prompt, *, before_send):
                before_send()
                ollama_active.set()
                if not release.wait(5):
                    raise RuntimeAdapterError("test synchronization timeout")
                return "ollama answer"
            client.generate.side_effect = generate
            with ThreadPoolExecutor(max_workers=2) as pool:
                first = pool.submit(call, "llama-amd")
                try:
                    self.assertTrue(managed_active.wait(3))
                    second = pool.submit(call, "nvidia")
                    self.assertTrue(ollama_active.wait(3))
                    state = self.request("/v1/scheduler")[1]
                    self.assertTrue(state["mixed_concurrency_enabled"])
                    self.assertEqual(state["active"], 2)
                    self.assertEqual(set(state["active_gpu_pci_addresses"]),
                                     {"0000:04:00.0", "0000:2d:00.0"})
                    self.assertEqual(len(state["reservations"]), 2)
                finally:
                    release.set()
                self.assertEqual(first.result()[0], 200)
                self.assertEqual(second.result()[0], 200)
        state = self.request("/v1/scheduler")[1]
        self.assertEqual(state["active"], 0)
        self.assertFalse(state["execution_state_uncertain"])
        self.assertEqual(state["reservations"], [])
        self.assertEqual(self.fake.state, "stopped")

    def test_mixed_same_gpu_residency_refuses_before_start(self):
        self.start_mixed_api()
        resident = {**EMPTY, "reported_model_count": 1,
                    "models": [{"name": "qwen:4b"}], "total_reported_vram_bytes": MIB}
        self.ollama.return_value.residency.return_value = resident
        code, body = self.request(runtime="llama-amd", model="qwen:4b", prompt="test")
        self.assertEqual(code, 503)
        self.assertIn("ollama_residency_not_empty", body["reasons"])
        self.factory.assert_not_called()
        self.assertEqual(self.request("/v1/scheduler")[1]["reservations"], [])

    def test_mixed_opposite_gpu_residency_allowed(self):
        self.start_mixed_api()
        resident = {**EMPTY, "reported_model_count": 1,
                    "models": [{"name": "qwen:4b"}], "total_reported_vram_bytes": MIB}
        nvidia, amd = Mock(), Mock()
        nvidia.residency.return_value = resident
        amd.residency.return_value = EMPTY
        self.ollama.side_effect = lambda **settings: (
            nvidia if settings["base_url"].endswith("11434") else amd)
        code, body = self.request(runtime="llama-amd", model="qwen:4b", prompt="test")
        self.assertEqual((code, body["response"]), (200, "answer"))
        self.assertEqual(self.fake.state, "stopped")

    def test_mixed_cleanup_failure_latches_shared_admission(self):
        self.start_mixed_api()
        self.fake.fail = "cleanup"
        self.assertEqual(self.request(runtime="llama-amd", model="qwen:4b", prompt="test")[0], 503)
        state = self.request("/v1/scheduler")[1]
        self.assertTrue(state["execution_state_uncertain"])
        self.assertEqual(state["active"], 0)
        with patch("openhybridai.api.create_runtime") as factory:
            code, body = self.request(runtime="nvidia", model="qwen:4b", prompt="test")
            self.assertEqual(code, 503)
            self.assertIn("execution_state_uncertain", body["reasons"])
            factory.assert_not_called()

    def test_mixed_ollama_failure_allows_owned_managed_cleanup(self):
        self.start_mixed_api()
        active, release = threading.Event(), threading.Event()
        def generate(prompt, *, before_send):
            before_send()
            active.set()
            if not release.wait(5):
                raise RuntimeAdapterError("test synchronization timeout")
            return "managed answer"
        self.fake.generate = generate
        with patch("openhybridai.api.create_runtime") as factory:
            client = factory.return_value
            self.mixed_ollama(client)
            def fail(model, prompt, *, before_send):
                before_send()
                raise RuntimeAdapterError("uncertain")
            client.generate.side_effect = fail
            with ThreadPoolExecutor(max_workers=1) as pool:
                first = pool.submit(self.request, runtime="llama-amd", model="qwen:4b", prompt="test")
                try:
                    self.assertTrue(active.wait(3))
                    self.assertEqual(self.request(runtime="nvidia", model="qwen:4b", prompt="test")[0], 503)
                    self.assertTrue(self.request("/v1/scheduler")[1]["execution_state_uncertain"])
                finally:
                    release.set()
                self.assertEqual(first.result()[0], 200)
        self.assertEqual(self.fake.state, "stopped")
        self.assertEqual(self.fake.stops, 1)
        state = self.request("/v1/scheduler")[1]
        self.assertTrue(state["execution_state_uncertain"])
        self.assertEqual(state["active"], 0)

    def test_mixed_ollama_authorization_holds_transition_lock(self):
        self.dispatch.admission = Mock()
        calls = []

        def authorize():
            acquired = self.dispatch._transition.acquire(blocking=False)
            if acquired:
                self.dispatch._transition.release()
            self.assertFalse(acquired)
            calls.append("committed")
            return []

        self.assertEqual(self.dispatch.require_ollama_clear("nvidia", authorize=authorize), [])
        self.assertEqual(calls, ["committed"])
        self.assertTrue(self.dispatch._transition.acquire(blocking=False))
        try:
            with self.assertRaises(DispatchRefused) as error:
                self.dispatch.require_ollama_clear("nvidia", authorize=authorize)
            self.assertIn("managed_transition_active", error.exception.reasons)
            self.assertEqual(calls, ["committed"])
        finally:
            self.dispatch._transition.release()

    def test_mixed_startup_transition_refuses_new_ollama_dispatch(self):
        self.start_mixed_api()
        active, release = threading.Event(), threading.Event()
        start = self.fake.start
        def paused_start(*, before_start):
            start(before_start=before_start)
            active.set()
            if not release.wait(5):
                raise RuntimeAdapterError("test synchronization timeout")
        self.fake.start = paused_start
        with patch("openhybridai.api.create_runtime") as factory:
            client = factory.return_value
            self.mixed_ollama(client)
            def generate(model, prompt, *, before_send):
                before_send()
                self.fail("generation should be refused before dispatch")
            client.generate.side_effect = generate
            with ThreadPoolExecutor(max_workers=1) as pool:
                first = pool.submit(self.request, runtime="llama-amd", model="qwen:4b", prompt="test")
                try:
                    self.assertTrue(active.wait(3))
                    code, body = self.request(runtime="nvidia", model="qwen:4b", prompt="test")
                    self.assertEqual(code, 503)
                    self.assertIn("managed_transition_active", body["reasons"])
                finally:
                    release.set()
                self.assertEqual(first.result()[0], 200)
        self.assertFalse(self.request("/v1/scheduler")[1]["execution_state_uncertain"])

    def start_resident_api(self, *, seconds=30, monitor=False):
        data = self.mixed_data()
        data["managed_execution"]["resident_idle_seconds"] = seconds
        self.config = self.load(data)
        StateStore(self.paths.state_dir / "openhybridai.sqlite3").record_event(
            "backend_validation", "completed", details={"backend": "test-key"})
        if not monitor:
            self.enterContext(patch.object(ManagedDispatch, "start"))
        self.start_api()
        return self.server.residency_manager

    def resident_request(self):
        return self.request(runtime="llama-amd", model="qwen:4b",
                            prompt="test", include_metrics=True)

    def wait_resident(self, expected=True):
        deadline = time.monotonic() + 5
        while time.monotonic() < deadline:
            state = self.request("/v1/scheduler")[1]
            if state["active"] == 0 and bool(state["resident_runtimes"]) == expected:
                return state
            time.sleep(0.01)
        self.fail("Unexpected residency state: " + str(state))

    def test_resident_opt_in_requires_mixed_and_bounded_integer(self):
        self.assertEqual(self.config["managed_execution"]["resident_idle_seconds"], 0)
        for seconds in (True, -1, 31, 2.0, "2"):
            data = self.mixed_data()
            data["managed_execution"]["resident_idle_seconds"] = seconds
            with self.subTest(seconds=seconds), self.assertRaises(ValueError):
                self.load(data)
        data = {**self.data, "managed_execution": {
            **self.data["managed_execution"], "resident_idle_seconds": 5}}
        with self.assertRaises(ValueError):
            self.load(data)

    def test_resident_reuses_manager_and_reservation(self):
        dispatch = self.start_resident_api()
        status, body = self.resident_request()
        self.assertEqual(status, 200)
        self.assertFalse(body["metrics"]["managed_reused"])
        self.assertIsNone(body["metrics"]["managed_cleanup_ms"])
        first = self.wait_resident()
        self.assertEqual(first["resident_gpu_pci_addresses"], ["0000:2d:00.0"])
        self.assertEqual(first["active_gpu_pci_addresses"], [])
        self.assertEqual(len(first["reservations"]), 1)
        self.assertEqual(first["reservations"], first["resident_reservations"])
        status, body = self.resident_request()
        self.assertEqual(status, 200)
        self.assertTrue(body["metrics"]["managed_reused"])
        self.assertEqual(body["metrics"]["managed_startup_ms"], 0)
        second = self.wait_resident()
        self.assertEqual(second["reservations"], first["reservations"])
        self.assertEqual((self.fake.starts, self.fake.generations, self.fake.stops), (1, 2, 0))
        dispatch.maintain(force=True)
        self.assertEqual(self.wait_resident(False)["reservations"], [])
        self.assertEqual(self.fake.stops, 1)

    def test_resident_expiry_monitor_and_release(self):
        self.start_resident_api(seconds=1, monitor=True)
        self.assertEqual(self.resident_request()[0], 200)
        self.wait_resident()
        self.assertEqual(self.wait_resident(False)["reservations"], [])
        self.assertEqual(self.fake.stops, 1)

    def test_resident_pressure_evicts_idle_only(self):
        dispatch = self.start_resident_api()
        self.assertEqual(self.resident_request()[0], 200)
        self.wait_resident()
        with patch.object(dispatch.guard, "check", return_value=(["ram_low"], {})):
            dispatch.maintain()
        self.assertEqual(self.wait_resident(False)["reservations"], [])
        self.assertEqual(self.fake.stops, 1)

    def test_resident_failed_reuse_cleans_and_releases(self):
        self.start_resident_api()
        self.assertEqual(self.resident_request()[0], 200)
        self.wait_resident()
        self.fake.fail = "generation"
        self.assertEqual(self.resident_request()[0], 503)
        self.assertEqual(self.wait_resident(False)["reservations"], [])
        self.assertEqual((self.fake.starts, self.fake.stops), (1, 1))

    def test_resident_cleanup_failure_blocks_all_new_work(self):
        dispatch = self.start_resident_api()
        self.assertEqual(self.resident_request()[0], 200)
        self.wait_resident()
        self.fake.fail = "cleanup"
        dispatch.maintain(force=True)
        state = self.wait_resident(False)
        self.assertTrue(state["execution_state_uncertain"])
        self.assertEqual(self.request(runtime="nvidia", model="qwen:4b", prompt="test")[0], 503)
        self.assertEqual(self.resident_request()[0], 503)
        dispatch.maintain(force=True)
        self.assertEqual(self.fake.stops, 1)

    def test_resident_shutdown_removes_owned_container(self):
        dispatch = self.start_resident_api()
        self.assertEqual(self.resident_request()[0], 200)
        self.wait_resident()
        dispatch.close()
        self.assertEqual(self.wait_resident(False)["reservations"], [])
        self.assertEqual(self.fake.state, "stopped")

    def test_resident_conflicting_queue_triggers_cleanup(self):
        dispatch = self.start_resident_api()
        self.assertEqual(self.resident_request()[0], 200)
        self.wait_resident()
        with patch("openhybridai.api.create_runtime") as factory:
            client = factory.return_value
            self.mixed_ollama(client)
            def generate(model, prompt, *, before_send):
                before_send()
                return "ollama answer"
            client.generate.side_effect = generate
            with ThreadPoolExecutor(max_workers=1) as pool:
                pending = pool.submit(self.request, runtime="amd", model="qwen:4b", prompt="test")
                deadline = time.monotonic() + 3
                try:
                    while not self.request("/v1/scheduler")[1]["pending"]:
                        self.assertLess(time.monotonic(), deadline)
                        time.sleep(0.01)
                    client.generate.assert_not_called()
                finally:
                    dispatch.maintain()
                self.assertEqual(pending.result()[0], 200)
        self.assertEqual(self.wait_resident(False)["reservations"], [])

    def test_resident_opposite_gpu_still_runs(self):
        self.start_resident_api()
        self.assertEqual(self.resident_request()[0], 200)
        initial = self.wait_resident()["resident_reservations"]
        with patch("openhybridai.api.create_runtime") as factory:
            client = factory.return_value
            self.mixed_ollama(client)
            def generate(model, prompt, *, before_send):
                before_send()
                return "ollama answer"
            client.generate.side_effect = generate
            self.assertEqual(self.request(runtime="nvidia", model="qwen:4b", prompt="test")[0], 200)
        self.assertEqual(self.wait_resident()["resident_reservations"], initial)
        self.assertEqual(self.fake.stops, 0)

    def test_resident_expired_before_claim_refuses_without_restart(self):
        dispatch = self.start_resident_api()
        self.assertEqual(self.resident_request()[0], 200)
        self.wait_resident()
        with dispatch._transition:
            name, manager, _ = dispatch._resident
            dispatch._resident = (name, manager, time.monotonic() - 1)
        code, body = self.resident_request()
        self.assertEqual(code, 503)
        self.assertIn("managed_residency_expired", body["reasons"])
        self.assertEqual(self.wait_resident(False)["reservations"], [])
        self.assertEqual((self.fake.starts, self.fake.generations, self.fake.stops), (1, 1, 1))

    def test_intelligent_reuses_owned_resident_and_keeps_exclusive_admission(self):
        self.start_resident_api()
        self.assertEqual(self.resident_request()[0], 200)
        first = self.wait_resident()["resident_reservations"]
        # Use the real ranking function with deterministic diagnostic probes.
        statuses = {name: {"state": "available", "authorized_models": ["qwen:4b"],
                           "validation_key": "test-key"} for name in ("nvidia", "amd")}
        snapshot = {"memory": {"total_bytes": 16000*MIB, "available_bytes": 10000*MIB,
                               "swap_total_bytes": 0, "swap_used_bytes": 0},
                    "cpu": {"utilization_percent": 1},
                    "gpus": [{"pci_address": pci, "status": "available",
                              "temperature_c": 45, "utilization_percent": 0,
                              "vram_total_bytes": 16000*MIB, "vram_used_bytes": 1000*MIB}
                             for pci in ("0000:04:00.0", "0000:2d:00.0")]}
        with patch("openhybridai.intelligent_router.probe_runtimes", return_value=statuses), \
             patch("openhybridai.intelligent_router.create_runtime") as factory, \
             patch("openhybridai.intelligent_router.verify_device"), \
             patch("openhybridai.intelligent_router.collect_resources", return_value=snapshot):
            factory.return_value.residency.return_value = EMPTY
            code, body = self.request(auto_route=True, intelligent_route=True,
                                      model="qwen:4b", prompt="test", include_metrics=True)
            self.assertEqual(code, 200)
            self.assertEqual(body["runtime"], "llama-amd")
            self.assertTrue(body["metrics"]["managed_reused"])
            self.assertEqual(body["routing"]["runtime"], "llama-amd")
        second = self.wait_resident()
        self.assertFalse(second["auto_exclusive_active"])
        self.assertEqual(second["resident_reservations"], first)
        self.assertEqual((self.fake.starts, self.fake.generations, self.fake.stops), (1, 2, 0))
