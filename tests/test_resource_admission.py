import http.client
import json
import socket
import tempfile
import threading
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, Mock, patch

from openhybridai.api import make_server
from openhybridai.resource_admission import ResourceAdmission, normalize_concurrency
from openhybridai.runtime import OllamaError
from openhybridai.state import StateStore
from openhybridai.storage import StoragePaths

MIB = 1024 * 1024
MAPPING = {"nvidia": "0000:04:00.0", "amd": "0000:2d:00.0"}
BUDGETS = {name: {"ram_mib": 1024, "vram_mib": 2048} for name in MAPPING}
SECTION = {"enabled": True, "runtime_budgets": BUDGETS}
GUARD = {"enabled": True, "adaptive_enabled": True,
         "desktop_gpu_pci_address": MAPPING["amd"]}


def config():
    return {"runtimes": MAPPING, "routing": {"gpu_pci_addresses": MAPPING},
            "desktop_guard": {**GUARD, "min_available_ram_mib": 2048,
                              "min_free_vram_mib": 512},
            "concurrency": SECTION}


def metrics(ram=8192, vram=6144, runtime="nvidia"):
    return {"memory": {"total_bytes": 16384 * MIB, "available_bytes": ram * MIB},
            "target_gpu": {"pci_address": MAPPING[runtime], "status": "partial", "vram_total_bytes": 8192 * MIB,
                           "vram_used_bytes": (8192 - vram) * MIB}}


def snapshot(ram=8192):
    return {"memory": {**metrics(ram)["memory"], "swap_total_bytes": 0, "swap_used_bytes": 0},
            "cpu": {"utilization_percent": 5},
            "gpus": [{"pci_address": address, "status": "partial",
                      "temperature_c": 50, "utilization_percent": 0,
                      "vram_total_bytes": 8192 * MIB, "vram_used_bytes": 1024 * MIB}
                     for address in MAPPING.values()]}


class ResourceAdmissionTests(unittest.TestCase):
    def setUp(self):
        self.a = ResourceAdmission(config(), wait_seconds=0.1)

    def test_selected_auto_excludes_other_gpu_and_releases(self):
        a = self.a
        self.assertTrue(a.acquire("foreground", "nvidia", exclusive=True))
        self.assertTrue(a.snapshot()["auto_exclusive_active"])
        self.assertFalse(a.acquire("foreground", "amd"))
        self.assertFalse(a.acquire("foreground", None))
        a.release("nvidia")
        self.assertFalse(a.snapshot()["auto_exclusive_active"])
        self.assertTrue(a.acquire("foreground", "amd"))
        self.assertFalse(a.acquire("foreground", "nvidia", exclusive=True))
        a.release("amd")

    def test_idle_reservation_counts_ram_and_excludes_same_pci(self):
        cfg = config()
        cfg["routing"] = {"gpu_pci_addresses": {**MAPPING, "llama-amd": MAPPING["amd"]}}
        cfg["concurrency"] = {"enabled": True, "runtime_budgets": {
            **BUDGETS, "llama-amd": BUDGETS["amd"]}}
        a = ResourceAdmission(cfg, wait_seconds=0.03,
                              managed_names=("llama-amd",), residency_enabled=True)
        self.assertTrue(a.acquire("foreground", "llama-amd"))
        self.assertEqual(a.reserve("llama-amd", "llama-amd", metrics(runtime="amd"))[0], [])
        self.assertEqual(a.authorize_dispatch("llama-amd", time.monotonic()), [])
        reservation = a.snapshot()["reservations"][0]
        self.assertTrue(a.park("llama-amd"))
        self.assertFalse(a.acquire("foreground", "amd"))
        self.assertFalse(a.acquire("foreground", None))
        self.assertTrue(a.acquire("foreground", "nvidia"))
        self.assertEqual(a.reserve("nvidia", "nvidia", metrics(ram=3500))[0],
                         ["reservation_ram_low"])
        self.assertEqual(a.reserve("nvidia", "nvidia", metrics())[0], [])
        self.assertTrue(a.acquire("foreground", "llama-amd"))
        self.assertFalse(a.claim_idle("llama-amd"))
        self.assertEqual(a.authorize_dispatch("llama-amd", time.monotonic()), [])
        self.assertTrue(a.park("llama-amd"))
        self.assertEqual(a.snapshot()["resident_reservations"], [reservation])
        self.assertTrue(a.claim_idle("llama-amd"))
        self.assertEqual(a.release("llama-amd"), reservation)
        a.release("nvidia")

    def test_managed_group_and_startup_budget_recheck(self):
        cfg = config()
        cfg["routing"] = {"gpu_pci_addresses": {
            **MAPPING, "llama-nvidia": MAPPING["nvidia"], "llama-amd": MAPPING["amd"]}}
        cfg["concurrency"] = {"enabled": True, "runtime_budgets": {
            **BUDGETS, "llama-nvidia": BUDGETS["nvidia"], "llama-amd": BUDGETS["amd"]}}
        a = ResourceAdmission(cfg, wait_seconds=0.03,
                              managed_names=("llama-nvidia", "llama-amd"))
        self.assertTrue(a.acquire("foreground", "llama-amd"))
        self.assertFalse(a.acquire("foreground", "amd"))
        self.assertFalse(a.acquire("foreground", "llama-nvidia"))
        self.assertTrue(a.acquire("foreground", "nvidia"))
        self.assertEqual(a.reserve("llama-amd", "llama-amd", metrics(runtime="amd"))[0], [])
        self.assertEqual(a.reserve("nvidia", "nvidia", metrics())[0], [])
        initial = a.snapshot()["reservations"]
        self.assertEqual(a.authorize_startup("llama-amd", metrics(ram=3500, runtime="amd"),
                                             time.monotonic()), ["reservation_ram_low"])
        self.assertEqual(a.authorize_startup("llama-amd", metrics(runtime="amd"),
                                             time.monotonic()), [])
        self.assertEqual(a.snapshot()["reservations"], initial)
        self.assertEqual(a.authorize_dispatch("llama-amd", time.monotonic()), [])
        with self.assertRaises(RuntimeError):
            a.authorize_startup("llama-amd", metrics(runtime="amd"), time.monotonic())
        a.release("llama-amd")
        a.release("nvidia")

    def test_physical_gpu_aliases_cannot_overlap(self):
        cfg = config()
        cfg["routing"] = {"gpu_pci_addresses": {**MAPPING, "llama-nvidia": MAPPING["nvidia"]}}
        cfg["concurrency"] = {"enabled": True, "runtime_budgets": {
            **BUDGETS, "llama-nvidia": BUDGETS["nvidia"]}}
        a = ResourceAdmission(cfg, wait_seconds=0.03)
        self.assertTrue(a.acquire("foreground", "nvidia"))
        # Conflict exists before either request reserves memory.
        self.assertFalse(a.acquire("foreground", "llama-nvidia"))
        self.assertTrue(a.acquire("foreground", "amd"))
        self.assertEqual(a.snapshot()["active_gpu_pci_addresses"], sorted(MAPPING.values()))
        a.release("nvidia")
        self.assertTrue(a.acquire("foreground", "llama-nvidia"))
        self.assertEqual(a.reserve("llama-nvidia", "llama-nvidia", metrics())[0], [])
        self.assertEqual(a.snapshot()["reservations"][0]["gpu_pci_address"], MAPPING["nvidia"])
        self.assertFalse(a.acquire("foreground", "nvidia"))
        a.release("llama-nvidia")
        a.release("amd")
        self.assertEqual(a.snapshot()["active_gpu_pci_addresses"], [])

    def test_wrong_or_missing_physical_identity_refuses_reservation(self):
        self.assertTrue(self.a.acquire("foreground", "nvidia"))
        for report in (metrics(runtime="amd"), metrics()):
            if report["target_gpu"]["pci_address"] == MAPPING["nvidia"]:
                del report["target_gpu"]["pci_address"]
            reasons, audit = self.a.reserve("nvidia", "nvidia", report)
            self.assertEqual(reasons, ["reservation_gpu_identity_mismatch"])
            self.assertEqual(audit["gpu_pci_address"], MAPPING["nvidia"])
            self.assertEqual(self.a.snapshot()["reservations"], [])
        self.assertEqual(self.a.reserve("nvidia", "nvidia", metrics())[0], [])
        self.a.release("nvidia")

    def test_auto_reservation_exposes_physical_identity(self):
        self.assertTrue(self.a.acquire("foreground", None))
        self.assertEqual(self.a.snapshot()["active_gpu_pci_addresses"], [])
        self.assertEqual(self.a.reserve(None, "amd", metrics(runtime="amd"))[0], [])
        self.assertEqual(self.a.snapshot()["active_gpu_pci_addresses"], [MAPPING["amd"]])
        self.assertFalse(self.a.acquire("foreground", "nvidia"))
        self.a.release(None)

    def test_invalid_or_incomplete_admission_mapping(self):
        for mapping in ({"nvidia": MAPPING["nvidia"]}, {**MAPPING, "amd": "invalid"},
                        {**MAPPING, "amd": "0000:2D:00.0"}):
            cfg = config()
            cfg["routing"] = {"gpu_pci_addresses": mapping}
            with self.assertRaises(ValueError):
                ResourceAdmission(cfg)

    def test_admission_copies_mapping_and_budgets(self):
        cfg = config()
        cfg["routing"] = {"gpu_pci_addresses": dict(MAPPING)}
        cfg["concurrency"] = {"enabled": True, "runtime_budgets": {
            n: dict(budget) for n, budget in BUDGETS.items()}}
        a = ResourceAdmission(cfg)
        cfg["routing"]["gpu_pci_addresses"]["nvidia"] = MAPPING["amd"]
        cfg["concurrency"]["runtime_budgets"]["nvidia"]["ram_mib"] = 1
        self.assertTrue(a.acquire("foreground", "nvidia"))
        self.assertEqual(a.reserve("nvidia", "nvidia", metrics())[1]["ram_mib"], 1024)
        self.assertEqual(a.snapshot()["active_gpu_pci_addresses"], [MAPPING["nvidia"]])
        a.release("nvidia")

    def test_configuration_opt_in_and_invalid(self):
        self.assertFalse(normalize_concurrency({}, config())["enabled"])
        self.assertEqual(normalize_concurrency(SECTION, config()), SECTION)
        for section in ({"enabled": 1}, {"enabled": True},
                        {"enabled": True, "runtime_budgets": {"nvidia": BUDGETS["nvidia"]}},
                        {"runtime_budgets": {"nvidia": {"ram_mib": True, "vram_mib": 1}}},
                        {"unknown": 1}):
            with self.subTest(section=section), self.assertRaises(ValueError):
                normalize_concurrency(section, config())
        bad = config()
        bad["desktop_guard"]["adaptive_enabled"] = False
        with self.assertRaises(ValueError):
            normalize_concurrency(SECTION, bad)
        bad = config()
        bad["routing"] = {"gpu_pci_addresses": {n: MAPPING["nvidia"] for n in MAPPING}}
        with self.assertRaises(ValueError):
            normalize_concurrency(SECTION, bad)

    def test_distinct_slots_and_exclusive_auto(self):
        self.assertTrue(self.a.acquire("foreground", "nvidia"))
        self.assertTrue(self.a.acquire("foreground", "amd"))
        self.assertEqual(self.a.snapshot()["active"], 2)
        self.assertFalse(self.a.acquire("foreground", "nvidia"))
        self.assertFalse(self.a.acquire("foreground", None))
        self.a.release("nvidia")
        self.a.release("amd")
        self.assertTrue(self.a.acquire("foreground", None))
        self.assertFalse(self.a.acquire("foreground", "amd"))
        self.assertEqual(self.a.reserve(None, "amd", metrics(runtime="amd"))[0], [])
        self.a.release(None)
        self.assertEqual(self.a.snapshot()["pending"], 0)

    def test_ram_accounting_and_release(self):
        for name in MAPPING:
            self.assertTrue(self.a.acquire("foreground", name))
        self.assertEqual(self.a.reserve("nvidia", "nvidia", metrics(ram=3500))[0], [])
        reasons, audit = self.a.reserve("amd", "amd", metrics(ram=3500, runtime="amd"))
        self.assertEqual(reasons, ["reservation_ram_low"])
        self.assertEqual(audit["required_available_ram_mib"], 4096)
        self.assertEqual(len(self.a.snapshot()["reservations"]), 1)
        released = self.a.release("nvidia")
        self.assertEqual(released["ram_mib"], 1024)
        self.assertEqual(self.a.reserve("amd", "amd", metrics(ram=3500, runtime="amd"))[0], [])
        self.a.release("amd")
        self.assertEqual(self.a.snapshot()["reservations"], [])

    def test_vram_and_unknown_metrics(self):
        self.a.acquire("foreground", "nvidia")
        self.assertEqual(self.a.reserve("nvidia", "nvidia", metrics(vram=2000))[0],
                         ["reservation_vram_low"])
        self.assertEqual(self.a.reserve("nvidia", "nvidia", {})[0],
                         ["reservation_ram_unknown", "reservation_vram_unknown"])
        self.assertEqual(self.a.reserve("nvidia", "nvidia", metrics(vram=2560))[0], [])
        self.a.release("nvidia")

    def test_uncertain_execution_blocks_waiters_and_new_admission(self):
        self.a.acquire("foreground", "nvidia")
        self.a.mark_uncertain()
        self.assertFalse(self.a.acquire("foreground", "amd"))
        self.assertIn("execution_state_uncertain",
                      self.a.reserve("nvidia", "nvidia", metrics())[0])
        self.a.release("nvidia")
        self.assertTrue(self.a.snapshot()["execution_state_uncertain"])
        self.assertFalse(self.a.acquire("foreground", "nvidia"))

    def test_expired_reservation_and_dispatch_authorization(self):
        self.assertTrue(self.a.acquire("foreground", "nvidia"))
        expired = time.monotonic() - 6
        self.assertIn("fresh_telemetry_expired",
                      self.a.reserve("nvidia", "nvidia", metrics(), observed_at=expired)[0])
        self.assertEqual(self.a.reserve("nvidia", "nvidia", metrics(),
                                       observed_at=time.monotonic())[0], [])
        self.assertEqual(self.a.authorize_dispatch("nvidia", expired),
                         ["fresh_telemetry_expired"])
        self.a.mark_uncertain()
        self.assertEqual(self.a.authorize_dispatch("nvidia", time.monotonic()),
                         ["execution_state_uncertain"])
        self.a.release("nvidia")
        self.assertEqual(self.a.snapshot()["reservations"], [])

    def test_dispatch_authorization_is_single_use(self):
        self.a.acquire("foreground", "nvidia")
        self.a.reserve("nvidia", "nvidia", metrics())
        self.assertEqual(self.a.authorize_dispatch("nvidia", time.monotonic()), [])
        with self.assertRaises(RuntimeError):
            self.a.authorize_dispatch("nvidia", time.monotonic())
        self.a.release("nvidia")
        self.a.acquire("foreground", "nvidia")
        self.a.reserve("nvidia", "nvidia", metrics())
        self.assertEqual(self.a.authorize_dispatch("nvidia", time.monotonic()), [])
        self.a.release("nvidia")

    def test_priority_queue_head_and_reserved_pending_slot(self):
        a = ResourceAdmission(config(), wait_seconds=2)
        a.acquire("foreground", "nvidia")
        order = []
        def wait(name, priority, slot):
            if a.acquire(priority, slot):
                order.append(name)
                a.release(slot)
        def pending(n):
            deadline = time.monotonic() + 1
            while a.snapshot()["pending"] != n:
                if time.monotonic() > deadline:
                    self.fail("Queue did not reach expected depth")
                time.sleep(0.005)
        with ThreadPoolExecutor(max_workers=4) as pool:
            try:
                jobs = [pool.submit(wait, "first-bg", "background", "nvidia")]
                pending(1)
                jobs.append(pool.submit(wait, "opp", "opportunistic", "nvidia"))
                pending(2)
                jobs.append(pool.submit(wait, "second-bg", "background", "nvidia"))
                pending(3)
                self.assertFalse(a.acquire("background", "amd"))
                jobs.append(pool.submit(wait, "fg", "foreground", "nvidia"))
                pending(4)
                self.assertFalse(a.acquire("foreground", "amd"))
            finally:
                a.release("nvidia")
            for job in jobs:
                job.result(timeout=3)
        self.assertEqual(order, ["fg", "first-bg", "second-bg", "opp"])


class ResourceAPITests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        paths = StoragePaths(root / "config", root / "state", root / "assets")
        paths.config_dir.mkdir()
        (paths.config_dir / "config.json").write_text(json.dumps({
            "ollama": {"default_runtime": "nvidia", "runtimes": {
                name: {"base_url": "http://127.0.0.1:" + str(port),
                       "allowed_models": ["test:tag"]}
                for name, port in (("nvidia", 11434), ("amd", 11435))}},
            "routing": {"gpu_pci_addresses": MAPPING}, "desktop_guard": GUARD,
            "concurrency": SECTION,
        }))
        store = StateStore(paths.state_dir / "openhybridai.sqlite3")
        for name in MAPPING:
            store.record_event("backend_validation", "completed", details={"backend": name})
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]
        with patch("openhybridai.api.StoragePaths.from_environment", return_value=paths), \
             patch("openhybridai.api.AdaptiveResourceManager.start"):
            self.server = make_server(port)
        self.addCleanup(self.server.server_close)
        thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        thread.start()
        self.addCleanup(self.server.shutdown)

    def request(self, method, path, payload=None):
        conn = http.client.HTTPConnection("127.0.0.1", self.server.server_port, timeout=8)
        try:
            conn.request(method, path, None if payload is None else json.dumps(payload),
                         headers={"Content-Type": "application/json"})
            with conn.getresponse() as response:
                return response.status, json.loads(response.read())
        finally:
            conn.close()

    def infer(self, runtime):
        return self.request("POST", "/v1/inference", {"runtime": runtime,
                            "model": "test:tag", "prompt": "private-test-text"})

    def client(self, name, generate):
        client = Mock()
        client.status.return_value = {"state": "available", "authorized_models": ["test:tag"],
                                      "validation_key": name}
        def guarded_generate(*args, before_send):
            before_send()
            if isinstance(generate, BaseException):
                raise generate
            return generate(*args)
        client.generate.side_effect = guarded_generate
        client.validation_key = name
        return client

    def test_concurrent_distinct_runtime_overlap_and_release(self):
        entered = {name: threading.Event() for name in MAPPING}
        leave = threading.Event()
        def generate(name):
            def run(*args):
                entered[name].set()
                if not leave.wait(5):
                    raise RuntimeError("test synchronization timeout")
                return "private-test-answer"
            return run
        clients = {name: self.client(name, generate(name)) for name in MAPPING}
        def factory(**settings):
            return clients["nvidia" if settings["base_url"].endswith("11434") else "amd"]
        with patch("openhybridai.api.collect_resources", side_effect=snapshot), \
             patch("openhybridai.api.create_runtime", side_effect=factory):
            with ThreadPoolExecutor(max_workers=2) as pool:
                first = pool.submit(self.infer, "nvidia")
                second = pool.submit(self.infer, "amd")
                try:
                    self.assertTrue(entered["nvidia"].wait(3))
                    self.assertTrue(entered["amd"].wait(3))
                    _, state = self.request("GET", "/v1/scheduler")
                    self.assertEqual(state["active"], 2)
                    self.assertEqual(len(state["reservations"]), 2)
                    self.assertEqual(state["active_gpu_pci_addresses"], sorted(MAPPING.values()))
                    self.assertEqual({r["gpu_pci_address"] for r in state["reservations"]}, set(MAPPING.values()))
                finally:
                    leave.set()
                self.assertEqual(first.result()[0], 200)
                self.assertEqual(second.result()[0], 200)
        deadline = time.monotonic() + 2
        while True:
            _, state = self.request("GET", "/v1/scheduler")
            _, body = self.request("GET", "/v1/events")
            events = [e for e in body["events"] if e["event_type"] == "resource_reservation"]
            if state["active"] == 0 and len(events) == 4:
                break
            self.assertLess(time.monotonic(), deadline)
            time.sleep(0.01)
        self.assertEqual(state["reservations"], [])
        self.assertEqual(state["active_gpu_pci_addresses"], [])
        self.assertEqual({e["details"]["gpu_pci_address"] for e in events}, set(MAPPING.values()))
        self.assertEqual({e["details"]["reservation_id"] for e in events if e["status"] == "reserved"},
                         {e["details"]["reservation_id"] for e in events if e["status"] == "released"})
        self.assertNotIn("private-test-text", json.dumps(body))
        self.assertNotIn("private-test-answer", json.dumps(body))

    def test_low_memory_no_generation(self):
        client = self.client("nvidia", lambda *args: "never")
        with patch("openhybridai.api.collect_resources", side_effect=lambda: snapshot(2500)), \
             patch("openhybridai.api.create_runtime", return_value=client):
            status, body = self.infer("nvidia")
            self.assertEqual(status, 503)
            self.assertEqual(body["reasons"], ["reservation_ram_low"])
            client.generate.assert_not_called()

    def test_generation_error_quarantines_new_admissions(self):
        client = self.client("nvidia", OllamaError("connection failed"))
        with patch("openhybridai.api.collect_resources", side_effect=snapshot), \
             patch("openhybridai.api.create_runtime", return_value=client):
            self.assertEqual(self.infer("nvidia")[0], 503)
            status, body = self.infer("amd")
            self.assertEqual(status, 503)
            self.assertEqual(body["reasons"], ["execution_state_uncertain"])
            client.generate.assert_called_once()
        _, state = self.request("GET", "/v1/scheduler")
        self.assertTrue(state["execution_state_uncertain"])

    def test_expiration_after_reservation_journal_prevents_dispatch(self):
        client = self.client("nvidia", lambda *args: "never")
        manager = self.server.resource_manager
        original = StateStore.record_event
        def record(store, event_type, status, *args, **kwargs):
            result = original(store, event_type, status, *args, **kwargs)
            if event_type == "resource_reservation" and status == "reserved":
                manager.clock = lambda: time.monotonic() + 6
            return result
        with patch("openhybridai.api.collect_resources", side_effect=snapshot), \
             patch("openhybridai.api.create_runtime", return_value=client), \
             patch.object(StateStore, "record_event", record):
            status, body = self.infer("nvidia")
            self.assertEqual(status, 503)
            self.assertEqual(body["reasons"], ["fresh_telemetry_expired"])
            client.generate.assert_not_called()
        _, state = self.request("GET", "/v1/scheduler")
        self.assertEqual(state["reservations"], [])

    def test_failure_between_reservation_and_dispatch_prevents_second_generation(self):
        second_reserved = threading.Event()
        first_finished = threading.Event()
        original = StateStore.record_event
        def record(store, event_type, status, *args, **kwargs):
            result = original(store, event_type, status, *args, **kwargs)
            if (event_type == "resource_reservation" and status == "reserved"
                    and kwargs["details"]["runtime"] == "amd"):
                second_reserved.set()
                if not first_finished.wait(3):
                    raise RuntimeError("test synchronization timeout")
            return result
        def fail(*args):
            if not second_reserved.wait(3):
                raise RuntimeError("test synchronization timeout")
            raise OllamaError("connection failed")
        nvidia = self.client("nvidia", fail)
        amd = self.client("amd", lambda *args: "never")
        def factory(**settings):
            return nvidia if settings["base_url"].endswith("11434") else amd
        with patch("openhybridai.api.collect_resources", side_effect=snapshot), \
             patch("openhybridai.api.create_runtime", side_effect=factory), \
             patch.object(StateStore, "record_event", record):
            with ThreadPoolExecutor(max_workers=2) as pool:
                first = pool.submit(self.infer, "nvidia")
                second = pool.submit(self.infer, "amd")
                try:
                    self.assertEqual(first.result(timeout=5)[0], 503)
                finally:
                    first_finished.set()
                status, body = second.result(timeout=5)
                self.assertEqual(status, 503)
                self.assertEqual(body["reasons"], ["execution_state_uncertain"])
                amd.generate.assert_not_called()

    def test_metadata_delay_refuses_actual_generation_transport_without_latch(self):
        manager = self.server.resource_manager
        requests = []
        model = "test:tag"

        def connection_factory(host, port, **kwargs):
            connection = MagicMock()
            def request(method, path, **kwargs):
                requests.append(path)
                if path == "/api/show":
                    manager.clock = lambda: time.monotonic() + 6
                if path == "/api/generate":
                    self.fail("Prompt must never reach generation transport")
                connection.path = path
            connection.request.side_effect = request
            response = connection.getresponse.return_value.__enter__.return_value
            response.status = 200
            def read(*args):
                return json.dumps({
                    "/api/version": {"version": "0.40.19"},
                    "/api/tags": {"models": [{"name": model}]},
                    "/api/show": {"details": {"format": "gguf"}},
                }[connection.path]).encode()
            response.read.side_effect = read
            return connection

        transport = SimpleNamespace(client=SimpleNamespace(
            HTTPConnection=connection_factory, HTTPException=http.client.HTTPException))
        with patch("openhybridai.api.collect_resources", side_effect=snapshot), \
             patch("openhybridai.runtime.http", transport), \
             patch.object(StateStore, "validated_backends",
                          return_value={"runtime:ollama:http://127.0.0.1:11434:0.40.19"}):
            status, body = self.request("POST", "/v1/inference", {"runtime": "nvidia",
                            "model": model, "prompt": "private-test-text", "keep_alive_seconds": 30})
        self.assertEqual(status, 503)
        self.assertEqual(body["reasons"], ["fresh_telemetry_expired"])
        self.assertEqual(requests, ["/api/version", "/api/tags", "/api/version",
                                    "/api/tags", "/api/show"])
        _, state = self.request("GET", "/v1/scheduler")
        self.assertFalse(state["execution_state_uncertain"])
        self.assertEqual(state["reservations"], [])

    def test_uncertainty_during_metadata_refuses_second_transport(self):
        second_metadata = threading.Event()
        first_finished = threading.Event()
        sent = []
        def first_generate(*args, before_send):
            before_send()
            if not second_metadata.wait(3):
                raise RuntimeError("test synchronization timeout")
            sent.append("nvidia")
            raise OllamaError("connection failed")
        def second_generate(*args, before_send):
            second_metadata.set()
            if not first_finished.wait(3):
                raise RuntimeError("test synchronization timeout")
            before_send()
            sent.append("amd")
            return "never"
        nvidia = self.client("nvidia", lambda *args: "never")
        amd = self.client("amd", lambda *args: "never")
        nvidia.generate.side_effect = first_generate
        amd.generate.side_effect = second_generate
        def factory(**settings):
            return nvidia if settings["base_url"].endswith("11434") else amd
        with patch("openhybridai.api.collect_resources", side_effect=snapshot), \
             patch("openhybridai.api.create_runtime", side_effect=factory):
            with ThreadPoolExecutor(max_workers=2) as pool:
                first = pool.submit(self.infer, "nvidia")
                second = pool.submit(self.infer, "amd")
                try:
                    self.assertEqual(first.result(timeout=5)[0], 503)
                finally:
                    first_finished.set()
                status, body = second.result(timeout=5)
        self.assertEqual(status, 503)
        self.assertEqual(body["reasons"], ["execution_state_uncertain"])
        self.assertEqual(sent, ["nvidia"])

    def test_unvalidated_runtime_never_generates(self):
        client = self.client("unknown", lambda *args: "never")
        with patch("openhybridai.api.create_runtime", return_value=client):
            self.assertEqual(self.infer("nvidia")[0], 503)
            client.generate.assert_not_called()

    def test_resident_preference_still_reserves_full_budget_and_releases(self):
        client = self.client("nvidia", lambda *args: "ok")
        with patch("openhybridai.api.route_resident", return_value="nvidia") as route, \
             patch("openhybridai.api.collect_resources", side_effect=snapshot), \
             patch("openhybridai.api.create_runtime", return_value=client):
            status, _ = self.request("POST", "/v1/inference", {
                "auto_route": True, "prefer_resident": True, "model": "test:tag",
                "prompt": "private-test-text"})
            self.assertEqual(status, 200)
            route.assert_called_once()
            self.assertEqual(route.call_args.args[3], "foreground")
        _, state = self.request("GET", "/v1/scheduler")
        self.assertEqual(state["reservations"], [])
        self.assertEqual(state["active"], 0)

    def test_resident_ranking_never_bypasses_final_reservation(self):
        client = self.client("nvidia", lambda *args: "never")
        low = snapshot()
        low["gpus"][0]["vram_used_bytes"] = 7000 * MIB
        with patch("openhybridai.api.route_resident", return_value="nvidia"), \
             patch("openhybridai.api.collect_resources", return_value=low), \
             patch("openhybridai.api.create_runtime", return_value=client):
            status, body = self.request("POST", "/v1/inference", {
                "auto_route": True, "prefer_resident": True, "model": "test:tag",
                "prompt": "private-test-text"})
            self.assertEqual(status, 503)
            self.assertIn("reservation_vram_low", body["reasons"])
            client.generate.assert_not_called()
        _, state = self.request("GET", "/v1/scheduler")
        self.assertEqual(state["reservations"], [])
        self.assertEqual(state["active"], 0)

    def test_intelligent_api_rechecks_real_reservation(self):
        client = self.client("nvidia", lambda *args: "answer")
        payload = {"auto_route": True, "intelligent_route": True,
                   "model": "test:tag", "prompt": "private-test-text"}
        report = {"runtime": "nvidia", "priority": "foreground", "candidates": [],
                  "excluded": {}, "performance_used": False}
        with patch("openhybridai.api.route_intelligent", return_value=("nvidia", report)), \
             patch("openhybridai.api.collect_resources", side_effect=lambda: snapshot(2500)), \
             patch("openhybridai.api.create_runtime", return_value=client):
            code, body = self.request("POST", "/v1/inference", payload)
            self.assertEqual(code, 503)
            self.assertEqual(body["reasons"], ["reservation_ram_low"])
            client.generate.assert_not_called()
        with patch("openhybridai.api.route_intelligent", return_value=("nvidia", report)), \
             patch("openhybridai.api.collect_resources", side_effect=snapshot), \
             patch("openhybridai.api.create_runtime", return_value=client):
            code, body = self.request("POST", "/v1/inference", payload)
            self.assertEqual(code, 200)
            self.assertEqual(body["routing"], report)
            client.generate.assert_called_once()

    def test_intelligent_option_requires_explicit_auto_and_boolean(self):
        for fields in ({"intelligent_route": 1, "auto_route": True},
                       {"intelligent_route": True},
                       {"intelligent_route": True, "auto_route": True, "prefer_resident": True},
                       {"intelligent_route": True, "auto_route": True, "runtime": "nvidia"}):
            with self.subTest(fields=fields), patch("openhybridai.api.route_intelligent") as router:
                status, _ = self.request("POST", "/v1/inference",
                    {"model": "test:tag", "prompt": "test", **fields})
                self.assertEqual(status, 400)
                router.assert_not_called()
