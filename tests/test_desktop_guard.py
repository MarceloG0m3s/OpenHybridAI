import http.client
import json
import socket
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch

from openhybridai.api import make_server
from openhybridai.desktop_guard import evaluate_guard, normalize_guard
from openhybridai.storage import StoragePaths

MIB = 1024 * 1024
MAPPINGS = {"nvidia": "0000:04:00.0", "amd": "0000:2d:00.0"}
SETTINGS = {"enabled": True, "desktop_gpu_pci_address": MAPPINGS["amd"]}


def snapshot():
    return {
        "memory": {"total_bytes": 16384 * MIB, "available_bytes": 8192 * MIB,
                   "swap_total_bytes": 4096 * MIB, "swap_used_bytes": 1024 * MIB},
        "cpu": {"utilization_percent": 10},
        "gpus": [
            {"pci_address": address, "status": "partial", "temperature_c": 60,
             "hotspot_c": None, "memory_temperature_c": None,
             "utilization_percent": 5, "vram_total_bytes": 6144 * MIB,
             "vram_used_bytes": 1024 * MIB}
            for address in MAPPINGS.values()
        ],
    }


class DesktopGuardTests(unittest.TestCase):
    def setUp(self):
        self.config = {
            "routing": {"gpu_pci_addresses": MAPPINGS},
            "desktop_guard": normalize_guard(SETTINGS, MAPPINGS, MAPPINGS),
        }

    def evaluate(self, readings, priority="foreground"):
        return evaluate_guard(self.config, "nvidia", priority, readings)

    def test_disabled_and_healthy(self):
        self.assertEqual(self.evaluate(snapshot()), [])
        self.assertEqual(self.evaluate(snapshot(), "background"), [])
        self.assertEqual(self.evaluate(snapshot(), "opportunistic"), [])
        self.config["desktop_guard"] = normalize_guard({}, {}, MAPPINGS)
        self.assertEqual(self.evaluate(None), [])

    def test_invalid_config_rejected(self):
        for overrides in ({"enabled": 1}, {"enabled": True},
                          {"min_available_ram_mib": 0}, {"max_gpu_temperature_c": True},
                          {"desktop_gpu_pci_address": "bad"}, {"unknown": 1}):
            with self.subTest(overrides=overrides), self.assertRaises(ValueError):
                normalize_guard(overrides, MAPPINGS, MAPPINGS)
        with self.assertRaises(ValueError):
            normalize_guard(SETTINGS, {}, MAPPINGS)

    def test_duplicate_target_readings_fail_closed_regardless_of_order(self):
        readings = snapshot()
        target = readings["gpus"][0]
        hot = {**target, "temperature_c": 95}
        for duplicates in ([target, hot], [hot, target]):
            readings["gpus"] = [*duplicates, snapshot()["gpus"][1]]
            for priority in ("foreground", "background", "opportunistic"):
                self.assertIn("target_telemetry_unknown", self.evaluate(readings, priority))
                self.assertIn("target_vram_unknown", self.evaluate(readings, priority))

    def test_duplicate_desktop_case_variant_blocks_background(self):
        readings = snapshot()
        desktop = readings["gpus"][1]
        readings["gpus"].append({**desktop, "pci_address": desktop["pci_address"].upper()})
        self.assertEqual(self.evaluate(readings, "foreground"), [])
        self.assertIn("desktop_telemetry_unknown", self.evaluate(readings, "background"))
        self.assertIn("desktop_utilization_unknown", self.evaluate(readings, "background"))

    def test_ram_vram_and_thermal_for_all_priorities(self):
        readings = snapshot()
        readings["memory"]["available_bytes"] = 1024 * MIB
        readings["gpus"][0].update(temperature_c=85, hotspot_c=95,
                                  memory_temperature_c=96, vram_used_bytes=6000 * MIB)
        for priority in ("foreground", "background", "opportunistic"):
            self.assertEqual(set(self.evaluate(readings, priority)), {
                "ram_low", "target_temperature_c_high", "target_hotspot_c_high",
                "target_memory_temperature_c_high", "target_vram_low"})

    def test_desktop_cpu_and_swap_pressure_background_only(self):
        readings = snapshot()
        readings["gpus"][1].update(utilization_percent=70, temperature_c=85)
        readings["cpu"]["utilization_percent"] = 90
        readings["memory"]["swap_used_bytes"] = 4096 * MIB
        self.assertEqual(self.evaluate(readings), [])
        for priority in ("background", "opportunistic"):
            self.assertEqual(set(self.evaluate(readings, priority)), {
                "cpu_high", "swap_occupancy_high", "desktop_temperature_c_high",
                "desktop_utilization_high"})

    def test_unknown_required_metrics_and_absent_optional_sensors(self):
        readings = snapshot()
        self.assertEqual(self.evaluate(readings), [])
        readings["memory"]["available_bytes"] = None
        readings["gpus"][0].update(temperature_c=None, vram_used_bytes=None)
        self.assertEqual(set(self.evaluate(readings)), {
            "ram_unknown", "target_temperature_c_unknown", "target_vram_unknown"})
        self.assertIn("target_telemetry_unknown", self.evaluate({"gpus": []}))
        self.assertEqual(self.evaluate(None), ["telemetry_unavailable"])

    def test_no_swap_and_exact_minimum(self):
        readings = snapshot()
        readings["memory"].update(swap_total_bytes=0, swap_used_bytes=0,
                                  available_bytes=2048 * MIB)
        readings["gpus"][0]["vram_used_bytes"] = (6144 - 512) * MIB
        self.assertEqual(self.evaluate(readings, "background"), [])

    def test_missing_desktop_cpu_and_swap_fail_closed(self):
        readings = snapshot()
        readings["cpu"]["utilization_percent"] = None
        readings["memory"]["swap_used_bytes"] = None
        readings["gpus"].pop()
        self.assertEqual(self.evaluate(readings), [])
        self.assertEqual(set(self.evaluate(readings, "background")), {
            "cpu_unknown", "swap_unknown", "desktop_telemetry_unknown",
            "desktop_utilization_unknown"})


class DesktopGuardAPITests(unittest.TestCase):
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
            "routing": {"gpu_pci_addresses": MAPPINGS},
            "desktop_guard": SETTINGS,
        }))
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]
        with patch("openhybridai.api.StoragePaths.from_environment", return_value=paths):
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

    def test_decline_no_dispatch_release_and_allow_next_request(self):
        readings = snapshot()
        readings["gpus"][1]["utilization_percent"] = 95
        payload = {"model": "test:tag", "prompt": "private-test-text", "priority": "background"}
        with patch("openhybridai.api.collect_resources", return_value=readings), \
             patch("openhybridai.api.create_runtime") as client:
            status, body = self.request("POST", "/v1/inference", payload)
            self.assertEqual(status, 503)
            self.assertIn("desktop_utilization_high", body["reasons"])
            client.assert_not_called()
            _, queue = self.request("GET", "/v1/scheduler")
            self.assertEqual((queue["active"], queue["pending"]), (0, 0))
            client.return_value.generate.return_value = "private-test-answer"
            client.return_value.validation_key = "test-backend"
            status, _ = self.request("POST", "/v1/inference", {**payload, "priority": "foreground"})
            self.assertEqual(status, 200)
            client.return_value.generate.assert_called_once_with("test:tag", "private-test-text")
        _, body = self.request("GET", "/v1/events")
        guard_events = [e for e in body["events"] if e["event_type"] == "desktop_guard"]
        self.assertEqual([e["status"] for e in guard_events], ["allowed", "deferred"])
        self.assertNotIn("private-test-text", json.dumps(body))
        self.assertNotIn("private-test-answer", json.dumps(body))

    def test_auto_route_guard_refuses_selected_runtime_without_fallback(self):
        readings = snapshot()
        readings["gpus"][1]["hotspot_c"] = 99
        with patch("openhybridai.api.route_local", return_value="amd") as route, \
             patch("openhybridai.api.collect_resources", return_value=readings), \
             patch("openhybridai.api.create_runtime") as client:
            status, body = self.request("POST", "/v1/inference", {
                "model": "test:tag", "prompt": "hi", "auto_route": True})
            self.assertEqual(status, 503)
            self.assertIn("target_hotspot_c_high", body["reasons"])
            route.assert_called_once()
            client.assert_not_called()

    def test_telemetry_exception_refuses_dispatch(self):
        with patch("openhybridai.api.collect_resources", side_effect=OSError("unavailable")), \
             patch("openhybridai.api.create_runtime") as client:
            status, body = self.request("POST", "/v1/inference", {
                "model": "test:tag", "prompt": "hi"})
            self.assertEqual(status, 503)
            self.assertEqual(body["reasons"], ["telemetry_unavailable"])
            client.assert_not_called()
