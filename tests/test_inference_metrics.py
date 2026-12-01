import unittest

from openhybridai.inference_metrics import ollama_metrics, llama_metrics


class InferenceMetricsTests(unittest.TestCase):
    def test_ollama_nanoseconds_and_rates(self):
        report = ollama_metrics({"prompt_eval_count": 40, "eval_count": 80,
                                 "prompt_eval_duration": 500000000,
                                 "eval_duration": 1000000000,
                                 "load_duration": 250000000,
                                 "total_duration": 1800000000})
        self.assertEqual(report["source"], "ollama")
        self.assertEqual(report["prompt_eval_ms"], 500)
        self.assertEqual(report["generation_ms"], 1000)
        self.assertEqual(report["load_ms"], 250)
        self.assertEqual(report["backend_total_ms"], 1800)
        self.assertEqual(report["prompt_tokens_per_second"], 80)
        self.assertEqual(report["generated_tokens_per_second"], 80)

    def test_llama_milliseconds_and_evaluated_count(self):
        report = llama_metrics({"timings": {"prompt_n": 35, "predicted_n": 90,
                                           "prompt_ms": 100, "predicted_ms": 900},
                                "usage": {"prompt_tokens": 400}})
        self.assertEqual(report["source"], "llama.cpp")
        self.assertEqual(report["prompt_eval_tokens"], 35)
        self.assertEqual(report["generated_tokens"], 90)
        self.assertEqual(report["prompt_tokens_per_second"], 350)
        self.assertEqual(report["generated_tokens_per_second"], 100)
        self.assertIsNone(report["load_ms"])
        self.assertIsNone(report["backend_total_ms"])

    def test_missing_timing_not_replaced_by_usage_or_zero(self):
        for report in (ollama_metrics({}), llama_metrics({"usage": {"completion_tokens": 12}}),
                       llama_metrics({"timings": []})):
            self.assertTrue(all(value is None for key, value in report.items() if key != "source"))

    def test_invalid_fields_are_not_returned(self):
        for value in (True, -1, "12", [], {}, float("nan"), float("inf"), 10**400):
            report = llama_metrics({"timings": {"prompt_n": value, "prompt_ms": value}})
            self.assertIsNone(report["prompt_eval_tokens"])
            self.assertIsNone(report["prompt_eval_ms"])
            self.assertIsNone(report["prompt_tokens_per_second"])

    def test_zero_duration_never_divides(self):
        report = llama_metrics({"timings": {"prompt_n": 40, "prompt_ms": 0,
                                           "predicted_n": 20, "predicted_ms": 1e-200}})
        self.assertIsNone(report["prompt_tokens_per_second"])
        self.assertIsNone(report["generated_tokens_per_second"])
        self.assertEqual(report["prompt_eval_ms"], 0)
