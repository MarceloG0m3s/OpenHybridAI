import http.client
import json
import socket
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from openhybridai.adaptive import AdaptiveResourceManager
from openhybridai.api import make_server
from openhybridai.desktop_guard import normalize_guard
from openhybridai.storage import StoragePaths

MIB = 1024 * 1024
MAPPING = {"nvidia": "0000:04:00.0", "amd": "0000:2d:00.0"}
SETTINGS = {"enabled": True, "adaptive_enabled": True,
            "desktop_gpu_pci_address": MAPPING["amd"]}


def healthy():
    return {"memory": {"total_bytes": 16384 * MIB, "available_bytes": 8192 * MIB,
                       "swap_total_bytes": 4096 * MIB, "swap_used_bytes": 0},
            "cpu": {"utilization_percent": 5},
            "gpus": [{"pci_address": address, "status": "partial",
                      "temperature_c": 50, "utilization_percent": 0,
                      "vram_total_bytes": 6144 * MIB, "vram_used_bytes": 1024 * MIB}
                     for address in MAPPING.values()]}


class AdaptiveTests(unittest.TestCase):
    def setUp(self):
        self.now = 0
        self.config = {"runtimes": MAPPING, "routing": {"gpu_pci_addresses": MAPPING},
                       "desktop_guard": normalize_guard(SETTINGS, MAPPING, MAPPING)}
        self.read = Mock(side_effect=healthy)
        self.manager = AdaptiveResourceManager(self.config, self.read, clock=lambda: self.now)

    def sample(self):
        self.now += 5
        self.manager.sample_once()

    def reasons(self, priority="background", name="nvidia"):
        return self.manager.check(name, priority)[0]

    def test_gradual_recovery_and_foreground(self):
        self.assertEqual(self.reasons("foreground"), [])
        self.assertEqual(self.reasons(), ["adaptive_telemetry_stale"])
        self.sample()
        self.assertEqual(self.reasons(), ["adaptive_recovery_pending"])
        self.assertEqual(self.reasons(), ["adaptive_recovery_pending"])
        self.sample()
        self.assertEqual(self.reasons(), [])
        self.assertEqual(self.reasons("opportunistic"), ["adaptive_recovery_pending"])
        self.sample()
        self.assertEqual(self.reasons("opportunistic"), [])

    def test_fresh_pressure_resets_recovery(self):
        for _ in range(3):
            self.sample()
        bad = healthy()
        bad["gpus"][1]["utilization_percent"] = 95
        self.read.side_effect = None
        self.read.return_value = bad
        self.assertEqual(self.reasons("foreground"), [])
        self.assertEqual(self.reasons(), ["desktop_utilization_high"])
        self.read.side_effect = healthy
        self.assertEqual(self.reasons(), ["adaptive_recovery_pending"])
        self.sample()
        self.assertEqual(self.reasons(), ["adaptive_recovery_pending"])
        self.sample()
        self.assertEqual(self.reasons(), [])

    def test_stale_gap_resets_credit(self):
        for _ in range(3):
            self.sample()
        self.now += 30
        self.assertEqual(self.reasons(), ["adaptive_telemetry_stale"])
        self.assertEqual(self.reasons("foreground"), [])
        self.sample()
        self.assertEqual(self.reasons(), ["adaptive_recovery_pending"])
        self.sample()
        self.assertEqual(self.reasons(), [])

    def test_target_specific_pressure(self):
        bad = healthy()
        bad["gpus"][0]["temperature_c"] = 90
        self.read.side_effect = None
        self.read.return_value = bad
        for _ in range(3):
            self.sample()
        self.assertEqual(self.reasons(name="nvidia"), ["target_temperature_c_high"])
        self.assertEqual(self.reasons(name="amd"), [])

    def test_missing_telemetry_resets_credit_and_denies_foreground(self):
        for _ in range(3):
            self.sample()
        self.read.side_effect = OSError("private failure")
        self.assertEqual(self.reasons("foreground"), ["telemetry_unavailable"])
        self.sample()
        self.read.side_effect = healthy
        self.sample()
        self.assertEqual(self.reasons(), ["adaptive_recovery_pending"])

    def test_audit_contains_only_selected_numeric_metrics(self):
        readings = healthy()
        readings["memory"]["secret"] = "never retain"
        readings["gpus"][0]["temperature_c"] = float("nan")
        self.read.side_effect = None
        self.read.return_value = readings
        self.sample()
        reasons, audit = self.manager.check("nvidia", "foreground")
        self.assertIn("target_temperature_c_unknown", reasons)
        self.assertIsNone(audit["fresh_metrics"]["target_gpu"]["temperature_c"])
        self.assertNotIn("never retain", json.dumps(audit, allow_nan=False))
        self.assertEqual(audit["limits"]["max_gpu_temperature_c"], 85)

    def test_ambiguous_gpu_identity_is_unknown_in_audit(self):
        for _ in range(3):
            self.sample()
        readings = healthy()
        readings["gpus"].append(dict(readings["gpus"][0]))
        self.read.side_effect = None
        self.read.return_value = readings
        reasons, audit = self.manager.check("nvidia", "foreground")
        self.assertIn("target_telemetry_unknown", reasons)
        self.assertIsNone(audit["fresh_metrics"]["target_gpu"]["pci_address"])
        self.assertIsNone(audit["fresh_metrics"]["target_gpu"]["vram_total_bytes"])
        self.assertEqual(self.manager.status()["runtimes"]["nvidia"]["healthy_samples"], 0)
        self.read.return_value = healthy()
        reasons, audit = self.manager.check("nvidia", "foreground")
        self.assertEqual(reasons, [])
        self.assertEqual(audit["fresh_metrics"]["target_gpu"]["pci_address"], MAPPING["nvidia"])
        self.assertEqual(audit["fresh_metrics"]["desktop_gpu"]["pci_address"], MAPPING["amd"])

    def test_disabled_no_periodic_reads(self):
        settings = normalize_guard({}, {}, MAPPING)
        manager = AdaptiveResourceManager({**self.config, "desktop_guard": settings}, self.read)
        manager.start()
        manager.sample_once()
        manager.close()
        self.read.assert_not_called()
        self.assertFalse(manager.status()["enabled"])

    def test_monitor_start_and_close(self):
        called = threading.Event()
        def collect():
            called.set()
            return healthy()
        manager = AdaptiveResourceManager(self.config, collect)
        try:
            manager.start()
            self.assertTrue(called.wait(2))
            self.assertEqual(manager.status()["runtimes"]["nvidia"]["healthy_samples"], 1)
        finally:
            manager.close()
        self.assertFalse(manager._thread.is_alive())

    def test_unexpected_failure_invalidates_all_recovery_and_decisions(self):
        for _ in range(3):
            self.sample()
        _, audit = self.manager.check("nvidia", "foreground")
        self.read.side_effect = RuntimeError("private collector failure")
        self.sample()
        state = self.manager.status()
        self.assertTrue(state["stale"])
        for value in state["runtimes"].values():
            self.assertEqual(value["healthy_samples"], 0)
            self.assertEqual(value["last_pressure_reasons"], ["telemetry_unavailable"])
        self.assertEqual(self.manager.decision_reasons(
            audit["fresh_started_monotonic"], audit["observation_epoch"]),
            ["telemetry_unavailable"])
        reasons, failed = self.manager.check("amd", "foreground")
        self.assertEqual(reasons, ["telemetry_unavailable"])
        self.assertNotIn("private collector failure", json.dumps(failed))
        self.read.side_effect = healthy
        self.sample()
        self.assertEqual(self.reasons(), ["adaptive_recovery_pending"])

    def test_slow_observation_and_expired_decision(self):
        self.sample()
        _, audit = self.manager.check("nvidia", "foreground")
        self.now += 6
        self.assertEqual(self.manager.decision_reasons(
            audit["fresh_started_monotonic"], audit["observation_epoch"]),
            ["fresh_telemetry_expired"])
        def slow():
            self.now += 6
            return healthy()
        self.read.side_effect = slow
        self.assertEqual(self.reasons("foreground"), ["telemetry_unavailable"])
        self.assertTrue(self.manager.status()["stale"])

    def test_timeout_does_not_spawn_duplicate_collectors_or_credit_late_result(self):
        entered = threading.Event()
        release = threading.Event()
        def blocked():
            entered.set()
            release.wait(2)
            return healthy()
        read = Mock(side_effect=blocked)
        manager = AdaptiveResourceManager(self.config, read)
        try:
            with patch("openhybridai.adaptive._COLLECTION_TIMEOUT", 0.05):
                manager.sample_once()
                self.assertTrue(entered.is_set())
                self.assertTrue(manager.status()["stale"])
                self.assertEqual(manager.check("nvidia", "foreground")[0],
                                 ["telemetry_unavailable"])
                read.assert_called_once()
                release.set()
                self.assertTrue(manager._inflight.wait(1))
                self.assertTrue(manager.status()["stale"])
                read.side_effect = healthy
                manager.sample_once()
                self.assertEqual(manager.status()["runtimes"]["nvidia"]["healthy_samples"], 1)
        finally:
            release.set()
            manager.close()

    def test_monitor_shutdown_with_blocked_collector(self):
        entered = threading.Event()
        release = threading.Event()
        def blocked():
            entered.set()
            release.wait(2)
            return healthy()
        manager = AdaptiveResourceManager(self.config, blocked)
        try:
            with patch("openhybridai.adaptive._COLLECTION_TIMEOUT", 0.05), \
                 patch("openhybridai.adaptive._CLOSE_TIMEOUT", 0.5):
                manager.start()
                self.assertTrue(entered.wait(1))
                start = time.monotonic()
                self.assertTrue(manager.close())
                self.assertLess(time.monotonic() - start, 1)
                self.assertFalse(manager._thread.is_alive())
                self.assertFalse(manager._inflight.is_set())
                self.assertEqual(manager.check("nvidia", "foreground")[0],
                                 ["telemetry_unavailable"])
        finally:
            release.set()
            if manager._inflight is not None:
                manager._inflight.wait(1)
            manager.close()

    def test_failed_monitor_start_can_close(self):
        with patch("openhybridai.adaptive.threading.Thread.start", side_effect=RuntimeError):
            with self.assertRaises(RuntimeError):
                self.manager.start()
        self.assertIsNone(self.manager._thread)
        self.assertTrue(self.manager.close())

    def test_settings_validation(self):
        for overrides in ({"adaptive_enabled": 1}, {"enabled": False},
                          {"sample_interval_seconds": 1},
                          {"background_recovery_samples": 4, "opportunistic_recovery_samples": 3}):
            with self.subTest(overrides=overrides), self.assertRaises(ValueError):
                normalize_guard({**SETTINGS, **overrides}, MAPPING, MAPPING)


class AdaptiveAPITests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        paths = StoragePaths(root / "config", root / "state", root / "assets")
        paths.config_dir.mkdir()
        (paths.config_dir / "config.json").write_text(json.dumps({
            "ollama": {"default_runtime": "nvidia", "runtimes": {
                "nvidia": {"base_url": "http://127.0.0.1:11434", "allowed_models": ["test:tag"]},
                "amd": {"base_url": "http://127.0.0.1:11435", "allowed_models": ["test:tag"]}}},
            "routing": {"gpu_pci_addresses": MAPPING}, "desktop_guard": SETTINGS,
        }))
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
        conn = http.client.HTTPConnection("127.0.0.1", self.server.server_port, timeout=5)
        try:
            conn.request(method, path, None if payload is None else json.dumps(payload),
                         headers={"Content-Type": "application/json"})
            with conn.getresponse() as response:
                return response.status, json.loads(response.read())
        finally:
            conn.close()

    def test_recovery_api_and_audit(self):
        manager = self.server.resource_manager
        payload = {"model": "test:tag", "prompt": "private-test-text", "priority": "background"}
        with patch("openhybridai.api.collect_resources", side_effect=healthy), \
             patch("openhybridai.api.create_runtime") as client:
            manager.sample_once()
            status, body = self.request("POST", "/v1/inference", payload)
            self.assertEqual(status, 503)
            self.assertEqual(body["reasons"], ["adaptive_recovery_pending"])
            client.assert_not_called()
            _, scheduler = self.request("GET", "/v1/scheduler")
            self.assertEqual((scheduler["active"], scheduler["pending"]), (0, 0))
            manager.sample_once()
            _, state = self.request("GET", "/v1/desktop-guard")
            self.assertEqual(state["runtimes"]["nvidia"]["healthy_samples"], 2)
            def generate(model, prompt, *, before_send):
                before_send()
                return "private-test-answer"
            client.return_value.generate.side_effect = generate
            client.return_value.validation_key = "test-backend"
            status, _ = self.request("POST", "/v1/inference", payload)
            self.assertEqual(status, 200)
            client.return_value.generate.assert_called_once()
            self.assertEqual(client.return_value.generate.call_args.args,
                             ("test:tag", "private-test-text"))
            self.assertTrue(callable(client.return_value.generate.call_args.kwargs["before_send"]))
        _, body = self.request("GET", "/v1/events")
        guards = [e for e in body["events"] if e["event_type"] == "desktop_guard"]
        self.assertEqual([e["status"] for e in guards], ["allowed", "deferred"])
        self.assertEqual(guards[0]["details"]["healthy_samples"], 2)
        self.assertEqual(guards[0]["details"]["fresh_metrics"]["cpu"]["utilization_percent"], 5)
        self.assertNotIn("private-test-text", json.dumps(body))
        self.assertNotIn("private-test-answer", json.dumps(body))
