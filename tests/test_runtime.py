import json
import os
import unittest
from unittest.mock import MagicMock, Mock, patch

from openhybridai.runtime import OllamaClient, OllamaError, DispatchRefused


MODEL = "qwen3:4b"


class OllamaClientTests(unittest.TestCase):
    def test_rejects_remote_or_ambiguous_endpoint(self):
        for url in ("https://example.com", "http://localhost:11434",
                    "http://127.0.0.1:11434?q=x", "http://127.0.0.1:11434/#",
                    "http://user@127.0.0.1:11434", "http://127.0.0.1",
                    "http://127.0.0.1:0", "http://127.0.0.1:11434/api"):
            with self.subTest(url=url), self.assertRaises(ValueError):
                OllamaClient(url)

    def test_accepts_loopback_endpoint(self):
        self.assertEqual(OllamaClient("127.0.0.1:11434").base_url,
                         "http://127.0.0.1:11434")
        self.assertEqual(OllamaClient("http://[::1]:11435").port, 11435)

    def test_requires_authorized_model_and_prompt(self):
        client = OllamaClient()
        with patch.object(client, "_request") as request:
            for model, prompt in (("", "hello"), (MODEL, " "), (MODEL, "hello"),
                                  ("qwen3:cloud", "hello"), ("ollama.com/x:tag", "hi")):
                with self.assertRaises(ValueError):
                    client.generate(model, prompt)
            request.assert_not_called()

    def test_rejects_redirect_without_following_or_using_proxy(self):
        client = OllamaClient()
        with patch.dict(os.environ, {"HTTP_PROXY": "http://example.com:8080"}), \
             patch("openhybridai.runtime.http.client.HTTPConnection") as connection:
            response = connection.return_value.getresponse.return_value.__enter__.return_value
            response.status = 302
            with self.assertRaises(OllamaError):
                client.status()
            connection.assert_called_once_with("127.0.0.1", 11434, timeout=5.0)
            connection.return_value.request.assert_called_once()

    def test_generation_requires_completed_response(self):
        client = OllamaClient(allowed_models=[MODEL])
        prefix = [{"version": "0.40.19"}, {"models": [{"name": MODEL}]},
                  {"details": {"format": "gguf"}}]
        for result in ({"done": False, "response": "hi", "model": MODEL},
                       {"done": True, "response": "", "model": MODEL},
                       {"done": True, "response": "hi", "model": MODEL, "remote_host": "remote"},
                       {"done": True, "response": "hi", "model": "other:tag"}):
            with patch.object(client, "_request", side_effect=prefix + [result]):
                with self.assertRaises(OllamaError):
                    client.generate(MODEL, "hello")
                self.assertIsNone(client.validation_key)
        with patch.object(client, "_request", side_effect=prefix + [
                {"done": True, "model": MODEL, "response": "hello"}]) as request:
            self.assertEqual(client.generate(MODEL, "hello"), "hello")
            self.assertEqual(request.call_count, 4)
            self.assertIn("11434:0.40.19", client.validation_key)

    def test_remote_or_missing_model_never_receives_prompt(self):
        client = OllamaClient(allowed_models=[MODEL])
        for responses in (
                [{"version": "0.40.19"}, {"models": []}],
                [{"version": "0.40.19"}, {"models": [{"name": MODEL}]},
                 {"details": {"format": "gguf"}, "remote_model": "remote"}]):
            with patch.object(client, "_request", side_effect=responses) as request:
                with self.assertRaises(OllamaError):
                    client.generate(MODEL, "private")
                self.assertTrue(all(call.args[0] != "/api/generate" for call in request.call_args_list))

    def test_before_send_runs_after_metadata_and_prevents_http_generation(self):
        client = OllamaClient(allowed_models=[MODEL])
        paths = []
        responses = {"/api/version": {"version": "0.40.19"},
                     "/api/tags": {"models": [{"name": MODEL}]},
                     "/api/show": {"details": {"format": "gguf"}},
                     "/api/generate": {"done": True, "model": MODEL, "response": "hello"}}
        def factory(*args, **kwargs):
            connection = MagicMock()
            def request(method, path, **kwargs):
                paths.append(path)
                connection.path = path
            connection.request.side_effect = request
            response = connection.getresponse.return_value.__enter__.return_value
            response.status = 200
            response.read.side_effect = lambda *args: json.dumps(responses[connection.path]).encode()
            return connection
        def refuse():
            self.assertEqual(paths, ["/api/version", "/api/tags", "/api/show"])
            raise DispatchRefused(["fresh_telemetry_expired"])
        with patch("openhybridai.runtime.http.client.HTTPConnection", side_effect=factory):
            with self.assertRaises(DispatchRefused):
                client.generate(MODEL, "private", before_send=refuse)
            self.assertIsNone(client.validation_key)
            self.assertNotIn("/api/generate", paths)
            paths.clear()
            def authorize():
                self.assertEqual(paths, ["/api/version", "/api/tags", "/api/show"])
            self.assertEqual(client.generate(MODEL, "hello", before_send=authorize), "hello")
            self.assertEqual(paths[-1], "/api/generate")

    def test_residency_empty_and_complete(self):
        client = OllamaClient(allowed_models=[MODEL])
        with patch.object(client, "_request", return_value={"models": []}) as request:
            report = client.residency()
            self.assertEqual(report, {"state": "available", "reported_model_count": 0,
                                      "omitted_model_count": 0, "models": [],
                                      "total_reported_vram_bytes": 0})
            request.assert_called_once_with("/api/ps")
        rows = [{"name": MODEL, "model": MODEL, "size": 3000, "size_vram": 2000,
                 "expires_at": "2026-11-29T20:00:00.123456789-03:00",
                 "context_length": 4096, "details": {"private": "not returned"}},
                {"name": "other:tag", "size": 200, "size_vram": 0,
                 "expires_at": "2026-11-29T23:00:00Z", "context_length": 2048}]
        with patch.object(client, "_request", return_value={"models": rows}) as request:
            report = client.residency()
            self.assertEqual(report["state"], "available")
            self.assertEqual(report["total_reported_vram_bytes"], 2000)
            self.assertTrue(report["models"][0]["authorized"])
            self.assertFalse(report["models"][1]["authorized"])
            self.assertEqual(report["models"][0]["expires_at"], "2026-11-29T23:00:00.123456+00:00")
            self.assertNotIn("not returned", json.dumps(report))
            self.assertIsNone(client.validation_key)
            request.assert_called_once_with("/api/ps")

    def test_residency_unknown_fields_are_not_zero(self):
        client = OllamaClient(allowed_models=[MODEL])
        row = {"name": MODEL, "size": True, "size_vram": -1,
               "expires_at": "private invalid timestamp", "context_length": False}
        with patch.object(client, "_request", return_value={"models": [row]}):
            report = client.residency()
        self.assertEqual(report["state"], "partial")
        self.assertIsNone(report["total_reported_vram_bytes"])
        for key in ("size_bytes", "vram_bytes", "expires_at", "context_length"):
            self.assertIsNone(report["models"][0][key])
        self.assertNotIn("private invalid timestamp", json.dumps(report))

    def test_residency_omissions_never_report_complete_total(self):
        client = OllamaClient(allowed_models=[MODEL])
        row = {"name": MODEL, "size": 10, "size_vram": 5}
        rows = [row, row, {"name": "cloud:tag", "remote_host": "secret"},
                {"name": "model:cloud"}, {"name": "wrong:tag", "model": "other:tag"},
                {"name": "invalid name"}, None]
        with patch.object(client, "_request", return_value={"models": rows}):
            report = client.residency()
        self.assertEqual(report["reported_model_count"], 7)
        self.assertEqual(report["omitted_model_count"], 6)
        self.assertEqual(len(report["models"]), 1)
        self.assertEqual(report["state"], "partial")
        self.assertIsNone(report["total_reported_vram_bytes"])
        self.assertNotIn("secret", json.dumps(report))

    def test_residency_rejects_invalid_lists_and_inconsistent_size(self):
        client = OllamaClient()
        for payload in ({}, {"models": {}}, {"models": [None] * 129}):
            with patch.object(client, "_request", return_value=payload):
                with self.assertRaises(OllamaError):
                    client.residency()
        with patch.object(client, "_request", return_value={
                "models": [{"name": MODEL, "size": 10, "size_vram": 11}]}):
            report = client.residency()
        self.assertIsNone(report["models"][0]["vram_bytes"])
        self.assertIsNone(report["total_reported_vram_bytes"])

    def test_keep_alive_is_optional_and_bounded(self):
        client = OllamaClient(allowed_models=[MODEL])
        responses = [{"version": "0.40.19"}, {"models": [{"name": MODEL}]},
                     {"details": {"format": "gguf"}},
                     {"done": True, "model": MODEL, "response": "ok"}]
        for seconds in (None, 1, 300):
            with patch.object(client, "_request", side_effect=responses) as request:
                self.assertEqual(client.generate(MODEL, "hi", keep_alive_seconds=seconds), "ok")
                generation = request.call_args.args[1]
                expected = {"model": MODEL, "prompt": "hi", "stream": False}
                if seconds is not None:
                    expected["keep_alive"] = seconds
                self.assertEqual(generation, expected)

    def test_invalid_keep_alive_never_calls_backend(self):
        client = OllamaClient(allowed_models=[MODEL])
        with patch.object(client, "_request") as request:
            for value in (0, -1, 301, True, False, 10.0, "10", [], {}):
                with self.subTest(value=value), self.assertRaises(ValueError):
                    client.generate(MODEL, "hi", keep_alive_seconds=value)
            request.assert_not_called()

    def test_generation_options_are_forwarded_to_ollama(self):
        client = OllamaClient(allowed_models=[MODEL])
        responses = [{"version": "0.40.19"}, {"models": [{"name": MODEL}]},
                     {"details": {"format": "gguf"}},
                     {"done": True, "model": MODEL, "response": "ok"}]
        with patch.object(client, "_request", side_effect=responses) as request:
            self.assertEqual(client.generate(MODEL, "hi", num_ctx=8192,
                                             num_predict=512), "ok")
        self.assertEqual(request.call_args.args[1]["options"],
                         {"num_ctx": 8192, "num_predict": 512})

    def test_invalid_generation_options_never_call_backend(self):
        client = OllamaClient(allowed_models=[MODEL])
        with patch.object(client, "_request") as request:
            for name, values in (("num_ctx", (255, 32769, True, 1.5)),
                                 ("num_predict", (0, 2049, True, 1.5))):
                for value in values:
                    with self.subTest(name=name, value=value), self.assertRaises(ValueError):
                        client.generate(MODEL, "hi", **{name: value})
            request.assert_not_called()

    def test_oversized_response(self):
        client = OllamaClient()
        with patch("openhybridai.runtime.http.client.HTTPConnection") as connection:
            response = connection.return_value.getresponse.return_value.__enter__.return_value
            response.status = 200
            response.read.return_value = b"x" * (2 * 1024 * 1024 + 1)
            with self.assertRaises(OllamaError):
                client.status()

    def test_native_metrics_only_from_completed_generation(self):
        client = OllamaClient(allowed_models=[MODEL])
        replies = [{"version": "0.40.19"}, {"models": [{"name": MODEL}]},
                   {"details": {"format": "gguf"}},
                   {"done": True, "model": MODEL, "response": "hello",
                    "eval_count": 90, "eval_duration": 1000000000}]
        with patch.object(client, "_request", side_effect=replies):
            self.assertEqual(client.generate(MODEL, "hi"), "hello")
        self.assertEqual(client.last_metrics["generated_tokens_per_second"], 90)
        with self.assertRaises(ValueError):
            client.generate("unauthorized:tag", "hi")
        self.assertIsNone(client.last_metrics)
        self.assertIsNone(client.validation_key)


if __name__ == "__main__":
    unittest.main()
