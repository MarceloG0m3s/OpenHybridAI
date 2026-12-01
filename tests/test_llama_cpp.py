import json
import unittest
from unittest.mock import MagicMock, Mock, patch

from openhybridai.runtime import create_runtime
from openhybridai.llama_cpp import LlamaCppClient
from openhybridai.runtime_contract import DispatchRefused, RuntimeAdapterError

MODEL = "qwen:4b"
PATH = "/models/qwen.gguf"
BASE = {"engine": "llama.cpp", "base_url": "127.0.0.1:11436",
        "allowed_models": [MODEL], "model_path": PATH}
HEALTH = {"status": "ok"}
PROPS = {"build_info": "b1234-abcdef1", "model_path": PATH,
         "total_slots": 1, "is_sleeping": False}
MODELS = {"data": [{"id": MODEL, "meta": {"n_vocab": 123}}]}
RESULT = {"object": "chat.completion", "model": MODEL,
          "choices": [{"finish_reason": "stop",
                       "message": {"role": "assistant", "content": "OK"}}]}


class LlamaCppTests(unittest.TestCase):
    def setUp(self):
        self.client = create_runtime(**BASE)

    def test_factory_explicit_and_capabilities(self):
        self.assertIsInstance(self.client, LlamaCppClient)
        self.assertEqual(self.client.base_url, "http://127.0.0.1:11436")
        self.assertTrue(self.client.capabilities.text_generation)
        self.assertTrue(self.client.capabilities.pre_dispatch_hook)
        self.assertFalse(self.client.capabilities.read_only_residency)
        self.assertFalse(self.client.capabilities.bounded_keep_alive)
        self.assertIsNone(self.client.validation_key)

    def test_invalid_settings_rejected_without_network(self):
        with patch("openhybridai.llama_cpp.http.client.HTTPConnection") as transport:
            for fields in (
                {"base_url": None}, {"base_url": "https://127.0.0.1:11436"},
                {"base_url": "http://example.com:80"}, {"base_url": "localhost:11436"},
                {"base_url": "http://127.0.0.1:11436/redirect"},
                {"base_url": "http://user@127.0.0.1:11436"},
                {"base_url": "127.0.0.1"}, {"base_url": "127.0.0.1:11436?"},
                {"allowed_models": []}, {"allowed_models": [MODEL, "other:tag"]},
                {"allowed_models": ["test:cloud"]}, {"model_path": None},
                {"model_path": "relative.gguf"}, {"model_path": "/models/../test.gguf"},
                {"model_path": "https://example.com/model.gguf"},
                {"model_path": "/models/test.bin"}, {"timeout": True},
            ):
                with self.subTest(fields=fields), self.assertRaises(ValueError):
                    create_runtime(**{**BASE, **fields})
            transport.assert_not_called()

    def test_status_checks_metadata_without_recording_execution(self):
        with patch.object(self.client, "_request", side_effect=[HEALTH, PROPS, MODELS]) as req:
            status = self.client.status()
        self.assertEqual([c.args[0] for c in req.call_args_list],
                         ["/health", "/props", "/v1/models"])
        self.assertEqual(status["authorized_models"], [MODEL])
        self.assertTrue(status["validation_key"].startswith(
            "runtime:llama.cpp:http://127.0.0.1:11436:b1234-abcdef1:"))
        self.assertNotIn(PATH, status["validation_key"])
        self.assertIsNone(self.client.validation_key)

    def test_identity_mismatch_or_unready_no_generation(self):
        for replies in (
            [{"status": "loading"}],
            [HEALTH, {**PROPS, "model_path": "/models/other.gguf"}],
            [HEALTH, {**PROPS, "is_sleeping": True}],
            [HEALTH, {**PROPS, "total_slots": True}],
            [HEALTH, {**PROPS, "total_slots": 2}],
            [HEALTH, {**PROPS, "build_info": "unknown"}],
            [HEALTH, PROPS, {"data": []}],
            [HEALTH, PROPS, {"data": [{"id": "other:tag", "meta": {"x": 1}}]}],
            [HEALTH, PROPS, {"data": [{"id": MODEL, "meta": None}]}],
            [HEALTH, PROPS, {"data": [{"id": MODEL, "meta": {"x": 1},
                                     "status": {"value": "loaded"}}]}],
        ):
            with self.subTest(replies=replies), patch.object(
                    self.client, "_request", side_effect=replies) as req:
                hook = Mock()
                with self.assertRaises(RuntimeAdapterError):
                    self.client.generate(MODEL, "hello", before_send=hook)
                self.assertNotIn("/v1/chat/completions", [c.args[0] for c in req.call_args_list])
                hook.assert_not_called()
                self.assertIsNone(self.client.validation_key)

    def test_invalid_request_and_unsupported_operations_before_network(self):
        hook = Mock()
        with patch.object(self.client, "_request") as req:
            for model, prompt, fields in (
                ("other:tag", "hi", {"before_send": hook}),
                (MODEL, " ", {"before_send": hook}),
                (MODEL, "a" * (1024 * 1024 + 1), {"before_send": hook}),
                (MODEL, "hi", {"before_send": hook, "keep_alive_seconds": 30}),
                (MODEL, "hi", {}),
            ):
                self.client.validation_key = "previous"
                with self.subTest(model=model, fields=fields), self.assertRaises(ValueError):
                    self.client.generate(model, prompt, **fields)
                self.assertIsNone(self.client.validation_key)
            with self.assertRaises(RuntimeAdapterError):
                self.client.residency()
            req.assert_not_called()
            hook.assert_not_called()

    def test_successful_generation_uses_bounded_text_only_payload(self):
        hook = Mock()
        with patch.object(self.client, "_request", side_effect=[HEALTH, PROPS, MODELS, RESULT]) as req:
            self.assertEqual(self.client.generate(MODEL, "hello", before_send=hook), "OK")
        self.assertEqual(req.call_args.args, ("/v1/chat/completions", {
            "model": MODEL, "messages": [{"role": "user", "content": "hello"}],
            "stream": False, "max_tokens": 256}))
        self.assertIs(req.call_args.kwargs["before_send"], hook)
        self.assertTrue(self.client.validation_key.startswith("runtime:llama.cpp:"))

    def test_incomplete_or_wrong_response_never_validates(self):
        for reply in (
            {**RESULT, "model": "other:tag"},
            {**RESULT, "choices": []},
            {**RESULT, "choices": [{"finish_reason": "length", "message": {"role": "assistant", "content": "OK"}}]},
            {**RESULT, "choices": [{"finish_reason": "stop", "message": {"role": "assistant", "content": " "}}]},
            {**RESULT, "choices": [{"finish_reason": "stop", "message": {"role": "assistant", "content": "OK", "tool_calls": [{}]}}]},
        ):
            self.client.validation_key = "previous"
            with self.subTest(reply=reply), patch.object(
                    self.client, "_request", side_effect=[HEALTH, PROPS, MODELS, reply]):
                with self.assertRaises(RuntimeAdapterError):
                    self.client.generate(MODEL, "hello", before_send=Mock())
                self.assertIsNone(self.client.validation_key)

    def test_transport_hook_refusal_prevents_send_and_closes(self):
        hook = Mock(side_effect=DispatchRefused(["fresh_telemetry_expired"]))
        with patch.object(self.client, "status", return_value={"validation_key": "key"}), \
             patch("openhybridai.llama_cpp.http.client.HTTPConnection") as conn:
            with self.assertRaises(DispatchRefused):
                self.client.generate(MODEL, "hello", before_send=hook)
            hook.assert_called_once_with()
            conn.return_value.request.assert_not_called()
            conn.return_value.close.assert_called_once_with()
        self.assertIsNone(self.client.validation_key)

    def test_actual_transport_order_and_bounded_response(self):
        events = []
        conn = MagicMock()
        conn.request.side_effect = lambda *args, **kw: events.append("send")
        response = conn.getresponse.return_value.__enter__.return_value
        response.status = 200
        response.read.return_value = json.dumps(RESULT).encode()
        with patch.object(self.client, "status", return_value={"validation_key": "key"}), \
             patch("openhybridai.llama_cpp.http.client.HTTPConnection", return_value=conn):
            self.assertEqual(self.client.generate(
                MODEL, "hello", before_send=lambda: events.append("authorize")), "OK")
        self.assertEqual(events, ["authorize", "send"])
        response.read.assert_called_once_with(2 * 1024 * 1024 + 1)
        conn.close.assert_called_once_with()

    def test_transport_errors_not_retried_or_redirected(self):
        for status, body in ((302, b""), (503, b""), (200, b"not-json"),
                             (200, b"x" * (2 * 1024 * 1024 + 1)),
                             (200, b'{"error":"private"}')):
            with self.subTest(status=status, size=len(body)), patch(
                    "openhybridai.llama_cpp.http.client.HTTPConnection") as factory:
                conn = factory.return_value
                response = conn.getresponse.return_value.__enter__.return_value
                response.status = status
                response.read.return_value = body
                with self.assertRaises(RuntimeAdapterError):
                    self.client.status()
                factory.assert_called_once()
                conn.request.assert_called_once()
                conn.close.assert_called_once()

    def test_native_metrics_only_from_completed_generation(self):
        result = {**RESULT, "timings": {"prompt_n": 35, "prompt_ms": 100,
                                        "predicted_n": 80, "predicted_ms": 1000}}
        with patch.object(self.client, "_request", side_effect=[HEALTH, PROPS, MODELS, result]):
            self.assertEqual(self.client.generate(MODEL, "hi", before_send=Mock()), "OK")
        self.assertEqual(self.client.last_metrics["generated_tokens_per_second"], 80)
        with self.assertRaises(ValueError):
            self.client.generate(MODEL, "hi")
        self.assertIsNone(self.client.last_metrics)
        self.assertIsNone(self.client.validation_key)
