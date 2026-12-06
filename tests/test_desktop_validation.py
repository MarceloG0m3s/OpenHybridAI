import contextlib
import io
import tempfile
import threading
import time
import unittest
from pathlib import Path

from openhybridai.desktop_validation import (
    APIError,
    build_inference_payload,
    _check_periodic_scheduler,
    _check_periodic_desktop_guard,
    _visual_evidence_stop_reason,
    check_desktop_guard,
    check_scheduler_state,
    inference_record,
    percentile,
    run_background_load,
    summarize_phase,
    validate_options,
    _write_report,
    build_parser,
)


class DesktopValidationMetricsTests(unittest.TestCase):
    def test_nearest_rank_percentiles_use_hand_derived_values(self):
        self.assertEqual(percentile([10, 20, 30, 40], 50), 20)
        self.assertEqual(percentile([10, 20, 30, 40], 95), 40)
        self.assertEqual(percentile([10, 20, 30, 40], 0), 10)
        self.assertEqual(percentile([], 95), None)

    def test_percentile_ignores_non_finite_and_invalid_samples(self):
        self.assertEqual(percentile([1, float("nan"), float("inf"), True, 3], 50), 1)
        with self.assertRaises(ValueError):
            percentile([1, 2], 101)

    def test_phase_summary_counts_gaps_against_baseline_without_pass_fail(self):
        result = summarize_phase([16.7, 17.0, 34.0], [4.0, 8.0], 16.7)
        self.assertEqual(result["frame_interval_ms_p50"], 17.0)
        self.assertEqual(result["frame_interval_ms_p95"], 34.0)
        self.assertEqual(result["frame_samples"], 3)
        self.assertAlmostEqual(result["long_frame_gap_threshold_ms"], 25.05)
        self.assertEqual(result["long_frame_gap_count"], 1)
        self.assertEqual(result["event_to_next_frame_ms_p50"], 4.0)
        self.assertNotIn("passed", result)

    def test_phase_summary_keeps_missing_baseline_and_empty_samples_null(self):
        result = summarize_phase([float("nan"), -1, True], [], None)
        self.assertEqual(result["frame_samples"], 0)
        self.assertIsNone(result["frame_interval_ms_p50"])
        self.assertIsNone(result["long_frame_gap_threshold_ms"])
        self.assertIsNone(result["long_frame_gap_count"])
        self.assertIsNone(result["event_to_next_frame_ms_p95"])

    def test_visual_completion_requires_ten_finite_frame_samples_in_each_phase(self):
        snapshot = {"display": {"width": 1920, "height": 1080,
                                "device_pixel_ratio": 1.0},
                    "phases": {phase: {"frame_intervals_ms": [16.0] * 10}
                               for phase in ("baseline", "load", "recovery")}}
        self.assertIsNone(_visual_evidence_stop_reason(snapshot))
        snapshot["rejected_batches"] = 1
        self.assertEqual(_visual_evidence_stop_reason(snapshot), "probe_batch_rejected")
        snapshot["rejected_batches"] = 0
        snapshot["phases"]["load"]["frame_intervals_ms"] = [16.0] * 9 + [float("nan")]
        self.assertEqual(_visual_evidence_stop_reason(snapshot), "insufficient_visual_samples")


class DesktopValidationSafetyTests(unittest.TestCase):
    def test_options_require_explicit_consent_and_bounded_durations(self):
        with tempfile.TemporaryDirectory() as folder:
            output = Path(folder) / "report.json"
            result = validate_options("nvidia", "qwen2.5:7b", 8765, output,
                                      60, 180, 60, 2.0, True, True)
            self.assertEqual(result, output)
            for args in (
                (60, 180, 60, 2.0, False, True),
                (60, 180, 60, 2.0, True, False),
                (9, 180, 60, 2.0, True, True),
                (60, 301, 60, 2.0, True, True),
                (60, 180, 60, 0.1, True, True),
            ):
                with self.assertRaises(ValueError):
                    validate_options("nvidia", "qwen2.5:7b", 8765, output, *args)

    def test_options_refuse_existing_output_and_nonlocal_model_names(self):
        with tempfile.TemporaryDirectory() as folder:
            output = Path(folder) / "report.json"
            output.write_text("keep", encoding="utf-8")
            with self.assertRaises(FileExistsError):
                validate_options("nvidia", "qwen2.5:7b", 8765, output,
                                 60, 180, 60, 2.0, True, True)
            output.unlink()
            with self.assertRaises(ValueError):
                validate_options("nvidia", "https://example.invalid/model", 8765, output,
                                 60, 180, 60, 2.0, True, True)

    def test_report_writer_never_removes_or_overwrites_existing_output(self):
        with tempfile.TemporaryDirectory() as folder:
            output = Path(folder) / "report.json"
            output.write_text("keep this", encoding="utf-8")
            with self.assertRaises(FileExistsError):
                _write_report(output, {"status": "complete"})
            self.assertEqual(output.read_text(encoding="utf-8"), "keep this")

    def test_cli_requires_explicit_runtime_model_output_and_confirmations(self):
        parser = build_parser()
        with contextlib.redirect_stderr(io.StringIO()):
            with self.assertRaises(SystemExit):
                parser.parse_args([])
        args = parser.parse_args(["--runtime", "nvidia", "--model", "qwen2.5:7b",
                                  "--output", "report.json", "--confirm-exclusive",
                                  "--confirm-inference"])
        self.assertEqual(args.baseline_seconds, 60)
        self.assertEqual(args.load_seconds, 180)
        self.assertEqual(args.recovery_seconds, 60)

    def test_guard_preflight_requires_fresh_healthy_background_admission(self):
        healthy = {"enabled": True, "stale": False, "background_recovery_samples": 2,
                   "runtimes": {"nvidia": {"healthy_samples": 3,
                                            "last_pressure_reasons": []}}}
        check_desktop_guard(healthy, "nvidia")
        for key, value in (("enabled", False), ("stale", True)):
            invalid = dict(healthy)
            invalid[key] = value
            with self.assertRaises(ValueError):
                check_desktop_guard(invalid, "nvidia")
        pressured = {**healthy, "runtimes": {
            "nvidia": {"healthy_samples": 0, "last_pressure_reasons": ["cpu_high"]}}}
        with self.assertRaises(ValueError):
            check_desktop_guard(pressured, "nvidia")

    def test_scheduler_uncertainty_or_existing_work_refuses_start(self):
        check_scheduler_state({"active": 0, "pending": 0,
                               "execution_state_uncertain": False})
        for snapshot in (
            {"active": 0, "pending": 0, "execution_state_uncertain": True},
            {"active": 1, "pending": 0, "execution_state_uncertain": False},
            {"active": 0, "pending": 1, "execution_state_uncertain": False},
        ):
            with self.assertRaises(ValueError):
                check_scheduler_state(snapshot)

    def test_periodic_scheduler_stops_followup_load_when_queue_becomes_busy(self):
        _check_periodic_scheduler({"active": 1, "pending": 0,
                                   "execution_state_uncertain": False})
        for snapshot, expected in (
            ({"active": 2, "pending": 0}, "scheduler_busy"),
            ({"active": 1, "pending": 1}, "scheduler_busy"),
            ({"active": 1, "pending": 0, "execution_state_uncertain": True},
             "scheduler_uncertain"),
        ):
            with self.assertRaisesRegex(ValueError, expected):
                _check_periodic_scheduler(snapshot)

    def test_periodic_guard_requires_explicit_fresh_runtime_health(self):
        healthy = {"enabled": True, "stale": False, "background_recovery_samples": 2,
                   "runtimes": {"nvidia": {"healthy_samples": 2,
                                            "last_pressure_reasons": []}}}
        _check_periodic_desktop_guard(healthy, "nvidia")
        for snapshot, expected in (
            ({**healthy, "runtimes": {}}, "api_telemetry_unavailable"),
            ({**healthy, "stale": True}, "desktop_guard_stale"),
            ({**healthy, "runtimes": {"nvidia": {"healthy_samples": 2,
                                                   "last_pressure_reasons": ["cpu_high"]}}},
             "desktop_guard_pressure"),
        ):
            with self.assertRaisesRegex(ValueError, expected):
                _check_periodic_desktop_guard(snapshot, "nvidia")

    def test_inference_payload_is_fixed_and_does_not_accept_user_prompt(self):
        payload = build_inference_payload("nvidia", "qwen2.5:7b")
        self.assertEqual(payload["runtime"], "nvidia")
        self.assertEqual(payload["model"], "qwen2.5:7b")
        self.assertEqual(payload["priority"], "background")
        self.assertTrue(payload["include_metrics"])
        self.assertNotIn("user_prompt", payload)

    def test_inference_record_discards_prompt_and_response_text(self):
        row = inference_record({"provider": "local", "runtime": "nvidia", "model": "qwen2.5:7b",
                                "prompt": "private", "response": "private output",
                                "metrics": {"backend": {"generated_tokens": 32,
                                                          "generated_tokens_per_second": 80.0},
                                            "ignored": "secret"}}, 450.0)
        self.assertEqual(row["request_ms"], 450.0)
        self.assertEqual(row["metrics"]["backend"]["generated_tokens"], 32)
        self.assertNotIn("prompt", row)
        self.assertNotIn("response", row)
        self.assertNotIn("ignored", row["metrics"])


class DesktopValidationLoadTests(unittest.TestCase):
    class FakeAPI:
        def __init__(self, *, delay=0, refusal=None):
            self.delay = delay
            self.refusal = refusal
            self.payloads = []

        def infer(self, payload):
            self.payloads.append(dict(payload))
            if self.delay:
                time.sleep(self.delay)
            if self.refusal is not None:
                raise APIError(self.refusal)
            return {"provider": "local", "runtime": payload["runtime"], "model": payload["model"],
                    "response": "discard me", "metrics": {}}

    def test_load_does_not_start_new_request_after_deadline_and_waits_for_current(self):
        api = self.FakeAPI(delay=0.08)
        result = run_background_load(api, "nvidia", "qwen2.5:7b", 0.02)
        self.assertEqual(len(api.payloads), 1)
        self.assertEqual(result["success_count"], 1)
        self.assertGreaterEqual(result["actual_duration_seconds"], 0.07)
        self.assertTrue(result["deadline_overrun"])

    def test_load_stops_on_api_refusal_without_repeating_the_request(self):
        api = self.FakeAPI(refusal=503)
        result = run_background_load(api, "nvidia", "qwen2.5:7b", 0.1)
        self.assertEqual(len(api.payloads), 1)
        self.assertEqual(result["success_count"], 0)
        self.assertEqual(result["refusal_statuses"], [503])

    def test_load_cancellation_stops_future_requests_and_finishes_current(self):
        api = self.FakeAPI(delay=0.08)
        cancel = threading.Event()
        timer = threading.Timer(0.02, cancel.set)
        timer.start()
        try:
            result = run_background_load(api, "nvidia", "qwen2.5:7b", 1,
                                         cancel_event=cancel)
        finally:
            timer.cancel()
        self.assertEqual(len(api.payloads), 1)
        self.assertEqual(result["success_count"], 1)
        self.assertTrue(result["cancelled"])


if __name__ == "__main__":
    unittest.main()
