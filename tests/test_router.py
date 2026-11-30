import unittest
from datetime import datetime, timedelta, timezone
from unittest.mock import patch

from openhybridai.router import choose_runtime, route_local, route_resident, RoutingError
from openhybridai.config import _normalize_routing


class RouterTests(unittest.TestCase):
    def setUp(self):
        self.config = _normalize_routing({
            "default_runtime": "nvidia",
            "runtimes": {"nvidia": {"allowed_models": ["test:tag"]},
                         "amd": {"allowed_models": ["test:tag"]}},
            "routing": {"gpu_pci_addresses": {"nvidia": "0000:04:00.0", "amd": "0000:2d:00.0"}}})
        self.statuses = {
            name: {"state": "available", "authorized_models": ["test:tag"], "validation_key": name}
            for name in self.config["runtimes"]}
        self.validated = {"nvidia", "amd"}
        self.snapshot = {"gpus": [
            {"pci_address": "0000:04:00.0", "status": "partial",
             "utilization_percent": 75, "vram_total_bytes": 600, "vram_used_bytes": 100},
            {"pci_address": "0000:2d:00.0", "status": "available",
             "utilization_percent": 2, "vram_total_bytes": 1600, "vram_used_bytes": 100}]}

    def choose(self):
        return choose_runtime(self.config, "test:tag", self.statuses, self.snapshot, self.validated)

    def test_prefers_lower_observed_utilization(self):
        self.assertEqual(self.choose(), "amd")
        self.snapshot["gpus"][1]["utilization_percent"] = 90
        self.assertEqual(self.choose(), "nvidia")

    def test_missing_metrics_or_unvalidated_endpoint_excluded(self):
        self.validated.remove("amd")
        self.assertEqual(self.choose(), "nvidia")
        self.snapshot["gpus"][0]["utilization_percent"] = None
        with self.assertRaises(RoutingError):
            self.choose()

    def test_model_authorization_and_unavailable_runtime(self):
        self.config["runtimes"]["amd"]["allowed_models"] = []
        self.assertEqual(self.choose(), "nvidia")
        self.statuses["nvidia"]["state"] = "unavailable"
        with self.assertRaises(RoutingError):
            self.choose()

    def test_mapping_is_explicit_and_unique(self):
        for mapping in ({"missing": "0000:04:00.0"}, {"amd": "bad"},
                        {"amd": "0000:04:00.0", "nvidia": "0000:04:00.0"}):
            with self.assertRaises(ValueError):
                _normalize_routing({**self.config, "routing": {"gpu_pci_addresses": mapping}})
        self.config["routing"]["gpu_pci_addresses"] = {}
        with patch("openhybridai.router.probe_runtimes") as probe:
            with self.assertRaises(RoutingError):
                route_local(self.config, "test:tag", self.validated)
            probe.assert_not_called()

    def resident_fixture(self):
        self.config = _normalize_routing({**self.config,
            "desktop_guard": {"enabled": True, "adaptive_enabled": True,
                              "desktop_gpu_pci_address": "0000:2d:00.0"},
            "concurrency": {"enabled": True, "runtime_budgets": {
                name: {"ram_mib": 1024, "vram_mib": 4096}
                for name in self.config["runtimes"]}}})
        mib = 1024 * 1024
        self.snapshot.update({
            "memory": {"total_bytes": 16384 * mib, "available_bytes": 8192 * mib,
                       "swap_total_bytes": 0, "swap_used_bytes": 0},
            "cpu": {"utilization_percent": 5}})
        for gpu in self.snapshot["gpus"]:
            gpu.update({"temperature_c": 50, "utilization_percent": 0,
                        "vram_total_bytes": 8192 * mib, "vram_used_bytes": 1024 * mib})
        # AMD wins the original free-memory tie break.
        self.snapshot["gpus"][1]["vram_total_bytes"] = 16384 * mib
        now = datetime(2026, 11, 30, tzinfo=timezone.utc)
        report = {"state": "available", "reported_model_count": 1,
                  "omitted_model_count": 0, "models": [{"name": "test:tag",
                  "authorized": True, "expires_at": (now + timedelta(seconds=60)).isoformat()}]}
        return now, report

    def resident_choose(self, now, reports):
        return choose_runtime(self.config, "test:tag", self.statuses, self.snapshot,
                              self.validated, residency=reports, priority="background", now=now)

    def test_resident_preference_is_only_tie_break(self):
        now, report = self.resident_fixture()
        self.assertEqual(self.choose(), "amd")
        self.assertEqual(self.resident_choose(now, {"nvidia": report}), "nvidia")
        self.snapshot["gpus"][0]["utilization_percent"] = 1
        self.assertEqual(self.resident_choose(now, {"nvidia": report}), "amd")

    def test_resident_does_not_discount_full_budget(self):
        now, report = self.resident_fixture()
        mib = 1024 * 1024
        self.snapshot["gpus"][0]["vram_used_bytes"] = 5000 * mib
        self.assertEqual(self.resident_choose(now, {"nvidia": report}), "amd")
        self.snapshot["gpus"][1]["vram_used_bytes"] = 14000 * mib
        with self.assertRaises(RoutingError):
            self.resident_choose(now, {"nvidia": report})

    def test_unknown_expired_and_partial_hints_do_not_win(self):
        now, report = self.resident_fixture()
        for candidate in (None, {**report, "state": "partial"},
                          {**report, "omitted_model_count": 1},
                          {**report, "models": [{**report["models"][0], "authorized": False}]},
                          {**report, "models": [{**report["models"][0], "expires_at": now.isoformat()}]},
                          {**report, "models": [{**report["models"][0],
                              "expires_at": (now + timedelta(seconds=10)).isoformat()}]}):
            with self.subTest(candidate=candidate):
                self.assertEqual(self.resident_choose(now, {"nvidia": candidate}), "amd")

    def test_resident_cannot_override_guard_or_validation(self):
        now, report = self.resident_fixture()
        self.snapshot["gpus"][0]["temperature_c"] = 85
        self.assertEqual(self.resident_choose(now, {"nvidia": report}), "amd")
        self.snapshot["gpus"][0]["temperature_c"] = 50
        self.validated.remove("nvidia")
        self.assertEqual(self.resident_choose(now, {"nvidia": report}), "amd")
        self.snapshot["memory"]["available_bytes"] = 2500 * 1024 * 1024
        with self.assertRaises(RoutingError):
            self.resident_choose(now, {"nvidia": report})
        self.config["desktop_guard"]["adaptive_enabled"] = False
        with self.assertRaises(RoutingError):
            self.resident_choose(now, {"nvidia": report})

    def test_residency_probe_failure_preserves_full_budget_ranking(self):
        self.resident_fixture()
        with patch("openhybridai.router.probe_runtimes", return_value=self.statuses), \
             patch("openhybridai.router.create_runtime") as client, \
             patch("openhybridai.router.collect_resources", return_value=self.snapshot) as collect:
            from openhybridai.runtime import OllamaError
            client.return_value.residency.side_effect = OllamaError("unavailable")
            self.assertEqual(route_resident(self.config, "test:tag", self.validated, "background"), "amd")
            self.assertEqual(client.return_value.residency.call_count, 2)
            collect.assert_called_once_with()
