import unittest
from unittest.mock import patch

from openhybridai.router import choose_runtime, route_local, RoutingError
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
