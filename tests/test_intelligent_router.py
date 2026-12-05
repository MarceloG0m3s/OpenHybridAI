import unittest
from datetime import datetime, timedelta, timezone
from openhybridai.intelligent_router import PerformanceHistory, choose_intelligent
from openhybridai.router import RoutingError
from openhybridai.config import _normalize_routing

MIB = 1024**2
MODEL = "test:tag"
MAPPING = {"nvidia": "0000:04:00.0", "amd": "0000:2d:00.0"}
EMPTY = {"state": "available", "reported_model_count": 0,
         "omitted_model_count": 0, "models": [], "total_reported_vram_bytes": 0}


class IntelligentRouterTests(unittest.TestCase):
    def setUp(self):
        budgets = {name: {"ram_mib": 3072, "vram_mib": 4096} for name in MAPPING}
        self.config = _normalize_routing({
            "default_runtime": "nvidia",
            "runtimes": {name: {"allowed_models": [MODEL]} for name in MAPPING},
            "routing": {"gpu_pci_addresses": MAPPING},
            "desktop_guard": {"enabled": True, "adaptive_enabled": True,
                              "desktop_gpu_pci_address": MAPPING["amd"]},
            "concurrency": {"enabled": True, "runtime_budgets": budgets}})
        self.config["managed_runtimes"] = {
            "llama-" + name: {"gpu_pci_address": pci, "model_alias": MODEL}
            for name, pci in MAPPING.items()}
        self.config["managed_execution"] = {"enabled": True, "mixed_concurrency": True,
            "startup_budgets": {"llama-" + name: budget for name, budget in budgets.items()}}
        self.statuses = {name: {"state": "available", "validation_key": name,
                                "authorized_models": [MODEL]} for name in MAPPING}
        self.validated = set(MAPPING)
        self.reports = {name: dict(EMPTY) for name in MAPPING}
        self.snapshot = {
            "memory": {"available_bytes": 10000*MIB, "total_bytes": 16000*MIB,
                       "swap_total_bytes": 0, "swap_used_bytes": 0},
            "cpu": {"utilization_percent": 2},
            "gpus": [{"pci_address": pci, "status": "available",
                      "temperature_c": 50, "utilization_percent": 0,
                      "vram_total_bytes": (8192 if name == "nvidia" else 16384)*MIB,
                      "vram_used_bytes": 1024*MIB} for name, pci in MAPPING.items()]}
        self.time = 10
        self.history = PerformanceHistory(clock=lambda: self.time)
        self.now = datetime(2026, 12, 4, tzinfo=timezone.utc)
        self.admission = {"resident_runtimes": [], "execution_state_uncertain": False}

    def choose(self, priority="foreground", allow_managed=True):
        return choose_intelligent(self.config, MODEL, self.statuses, self.snapshot,
                                  self.validated, self.reports, self.history,
                                  self.admission, priority, now=self.now,
                                  managed_available=self.config["managed_runtimes"],
                                  allow_managed=allow_managed)

    def sample(self, name, rate, times=2, identity=None):
        managed = name.startswith("llama-")
        for _ in range(times):
            self.history.record(name, MODEL, identity or name, {
                "source": "llama.cpp" if managed else "ollama",
                "generated_tokens": 40, "generated_tokens_per_second": rate},
                managed=managed)

    def warm(self, name, seconds=60):
        self.reports[name] = {**EMPTY, "reported_model_count": 1,
                              "models": [{"name": MODEL, "authorized": True,
                                          "expires_at": (self.now + timedelta(seconds=seconds)).isoformat()}]}

    def test_unvalidated_managed_excluded_and_fallback_deterministic(self):
        winner, audit = self.choose()
        self.assertEqual(winner, "amd")
        self.assertEqual(audit["excluded"]["llama-amd"], "managed_not_validated")
        self.assertFalse(audit["performance_used"])

    def test_comparable_performance_can_change_winner(self):
        self.sample("nvidia", 150)
        self.sample("amd", 90)
        winner, audit = self.choose()
        self.assertEqual(winner, "nvidia")
        self.assertTrue(audit["performance_used"])
        self.time += 901
        self.assertEqual(self.choose()[0], "amd")

    def test_one_sample_or_changed_identity_never_dominates(self):
        self.sample("nvidia", 1000, times=1)
        self.sample("amd", 50)
        self.assertEqual(self.choose()[0], "amd")
        self.sample("nvidia", 1000, identity="old-version")
        self.assertEqual(self.choose()[0], "amd")

    def test_residency_beats_small_pressure_difference_but_not_large(self):
        self.warm("nvidia")
        self.snapshot["gpus"][0]["utilization_percent"] = 4
        self.assertEqual(self.choose()[0], "nvidia")
        self.snapshot["gpus"][0]["utilization_percent"] = 25
        self.assertEqual(self.choose()[0], "amd")
        self.snapshot["gpus"][0]["utilization_percent"] = 0
        self.warm("nvidia", seconds=5)
        self.assertEqual(self.choose()[0], "amd")

    def test_background_prefers_non_desktop_gpu(self):
        self.sample("amd", 1000)
        self.sample("nvidia", 50)
        self.assertEqual(self.choose("background")[0], "nvidia")

    def test_managed_warm_eligible_only_after_validation_and_compatible_inventory(self):
        self.sample("llama-amd", 140)
        self.admission["resident_runtimes"] = ["llama-amd"]
        self.snapshot["memory"]["available_bytes"] = 3500*MIB
        self.assertEqual(self.choose()[0], "llama-amd")
        self.warm("amd")
        with self.assertRaises(RoutingError):
            self.choose()

    def test_managed_cold_needs_full_budget_and_idle_gpu(self):
        self.sample("llama-amd", 200)
        self.sample("amd", 90)
        self.sample("nvidia", 80)
        self.assertEqual(self.choose()[0], "llama-amd")
        self.snapshot["gpus"][1]["utilization_percent"] = 21
        self.assertEqual(self.choose()[0], "nvidia")
        self.snapshot["gpus"][1]["utilization_percent"] = 0
        self.snapshot["gpus"][1]["vram_used_bytes"] = 15000*MIB
        self.assertEqual(self.choose()[0], "nvidia")

    def test_keepalive_option_excludes_managed(self):
        self.sample("llama-amd", 200)
        self.admission["resident_runtimes"] = ["llama-amd"]
        self.assertEqual(self.choose(allow_managed=False)[0], "amd")

    def test_guard_duplicate_pci_and_uncertainty_fail_closed(self):
        self.sample("amd", 1000)
        self.snapshot["gpus"][1]["temperature_c"] = 85
        self.assertEqual(self.choose()[0], "nvidia")
        self.snapshot["gpus"].append(dict(self.snapshot["gpus"][0]))
        with self.assertRaises(RoutingError):
            self.choose()
        self.admission["execution_state_uncertain"] = True
        with self.assertRaises(RoutingError):
            self.choose()

    def test_invalid_metrics_never_become_ranking_evidence(self):
        for count, rate in ((True, 100), (1, 100), (50, float("nan")), (50, 0), (50, True)):
            self.history.record("amd", MODEL, "amd", {
                "source": "ollama", "generated_tokens": count,
                "generated_tokens_per_second": rate})
        self.assertIsNone(self.history.rate("amd", MODEL, "amd"))
