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

    def test_oversized_response(self):
        client = OllamaClient()
        with patch("openhybridai.runtime.http.client.HTTPConnection") as connection:
            response = connection.return_value.getresponse.return_value.__enter__.return_value
            response.status = 200
            response.read.return_value = b"x" * (2 * 1024 * 1024 + 1)
            with self.assertRaises(OllamaError):
                client.status()


if __name__ == "__main__":
    unittest.main()
