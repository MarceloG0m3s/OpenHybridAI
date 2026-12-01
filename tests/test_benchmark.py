import unittest
from copy import deepcopy
from unittest.mock import patch

from openhybridai.benchmark import trial_order, summarize, sampled_resources, validate_config, _wait_empty


class BenchmarkTests(unittest.TestCase):
    def setUp(self):
        self.names = ["nvidia", "amd", "llama-nvidia", "llama-amd"]
        self.config = {
            "managed_execution": {"enabled": True},
            "concurrency": {"enabled": False},
            "desktop_guard": {"enabled": True, "adaptive_enabled": True},
            "runtimes": {n: {"allowed_models": ["qwen:4b"]} for n in self.names[:2]},
            "routing": {"gpu_pci_addresses": {"nvidia": "pci1", "amd": "pci2"}},
            "managed_runtimes": {
                "llama-nvidia": {"gpu_pci_address": "pci1", "backend": "cuda",
                                 "cuda_cache_enabled": True, "model_alias": "qwen:4b",
                                 "model_sha256": "a" * 64},
                "llama-amd": {"gpu_pci_address": "pci2", "backend": "vulkan",
                              "model_alias": "qwen:4b", "model_sha256": "a" * 64}}}

    def test_matched_order_rotates(self):
        order = trial_order(self.names, 3)
        self.assertEqual(len(order), 12)
        for index in range(3):
            names = [name for i, name in order if i == index]
            self.assertEqual(set(names), set(self.names))
            self.assertEqual(names[0], self.names[index])

    def test_summary_medians_do_not_treat_missing_as_zero(self):
        rows = [{"runtime": "a", "latency_ms": t,
                 "metrics": {"backend": {"generated_tokens_per_second": v}}}
                for t, v in ((10, 100), (30, None), (20, 200))]
        report = summarize(rows)["a"]
        self.assertEqual(report["samples"], 3)
        self.assertEqual(report["latency_median_ms"], 20)
        self.assertEqual(report["generated_tokens_per_second_median"], 150)
        self.assertEqual(report["generated_tokens_per_second_samples"], 2)
        self.assertIsNone(report["load_ms_median"])

    def test_sampled_resources_preserve_missing_and_valid_zero(self):
        report = sampled_resources([
            {"available_ram_bytes": 100, "target_gpu": {"power_w": 10, "temperature_c": None,
                                                       "utilization_percent": 0}},
            {"available_ram_bytes": 80, "target_gpu": {"power_w": 20, "temperature_c": 50,
                                                      "utilization_percent": 80}}])
        self.assertEqual(report["samples"], 2)
        self.assertEqual(report["ram_available_bytes_min_observed"], 80)
        self.assertEqual(report["power_w_mean_sampled"], 15)
        self.assertEqual(report["utilization_percent_max_observed"], 80)
        self.assertIsNone(report["hotspot_c_max_observed"])
        self.assertIsNone(sampled_resources([])["power_w_mean_sampled"])

    def test_requires_guard_and_explicit_four_runtimes(self):
        validate_config(self.config, "qwen:4b", self.names)
        for section, key, value in (("managed_execution", "enabled", False),
                                    ("concurrency", "enabled", True),
                                    ("desktop_guard", "adaptive_enabled", False)):
            config = deepcopy(self.config)
            config[section][key] = value
            with self.assertRaises(ValueError):
                validate_config(config, "qwen:4b", self.names)
        with self.assertRaises(ValueError):
            validate_config(self.config, "qwen:4b", self.names[:2])

    def test_requires_matching_model_and_cache(self):
        for key, value in (("model_alias", "other:4b"), ("model_sha256", "b"*64),
                           ("cuda_cache_enabled", False)):
            config = deepcopy(self.config)
            config["managed_runtimes"]["llama-nvidia"][key] = value
            with self.assertRaises(ValueError):
                validate_config(config, "qwen:4b", self.names)

    def test_incomplete_residency_refuses_without_generation(self):
        with patch("openhybridai.benchmark.create_runtime") as factory:
            factory.return_value.residency.return_value = {"state": "partial", "omitted_model_count": 1}
            with self.assertRaises(RuntimeError):
                _wait_empty(self.config)
            factory.return_value.generate.assert_not_called()
