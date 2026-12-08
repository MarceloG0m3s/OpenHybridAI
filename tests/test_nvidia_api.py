import json
import os
import stat
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

from openhybridai import nvidia_api


class NVIDIAKeyStorageTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.environment = patch.dict(os.environ, {
            "XDG_CONFIG_HOME": self.temp.name,
            "NVIDIA_API_KEY": "env-key-must-not-override-file",
        }, clear=True)
        self.environment.start()
        self.addCleanup(self.environment.stop)
        self.path = Path(self.temp.name) / "openhybridai" / "nvidia.env"

    def test_key_is_private_server_side_and_blank_file_disables_env_fallback(self):
        nvidia_api.save_api_key("nvapi-test-key")
        self.assertTrue(nvidia_api.configured())
        self.assertEqual(stat.S_IMODE(self.path.stat().st_mode), 0o600)
        self.assertEqual(stat.S_IMODE(self.path.parent.stat().st_mode), 0o700)
        self.assertEqual(self.path.read_text(), "NVIDIA_API_KEY=nvapi-test-key\n")

        nvidia_api.save_api_key("")
        self.assertFalse(nvidia_api.configured())
        self.assertEqual(self.path.read_text(), "NVIDIA_API_KEY=\n")

    def test_invalid_key_does_not_replace_existing_key(self):
        nvidia_api.save_api_key("nvapi-original")
        for value in ("bad key", "has=equals", "token;command", "é", "x" * 4097):
            with self.subTest(value=value[:20]), self.assertRaises(ValueError):
                nvidia_api.save_api_key(value)
        self.assertEqual(self.path.read_text(), "NVIDIA_API_KEY=nvapi-original\n")

    def test_symbolic_link_key_file_is_rejected(self):
        self.path.parent.mkdir(mode=0o700)
        target = Path(self.temp.name) / "outside"
        target.write_text("preserve me")
        self.path.symlink_to(target)
        with self.assertRaises(OSError):
            nvidia_api.save_api_key("nvapi-new")
        self.assertEqual(target.read_text(), "preserve me")

    def test_insecure_existing_key_file_is_not_read(self):
        self.path.parent.mkdir(mode=0o700)
        self.path.write_text("NVIDIA_API_KEY=nvapi-insecure\n")
        self.path.chmod(0o644)
        self.assertFalse(nvidia_api.configured())


class NVIDIARequestTests(unittest.TestCase):
    def test_request_uses_fixed_endpoint_model_and_bounded_nonstreaming_body(self):
        response = MagicMock()
        response.status = 200
        response.read.return_value = json.dumps({"choices": [{"message": {
            "content": "Safe answer"}}]}).encode()
        connection = MagicMock()
        connection.getresponse.return_value.__enter__.return_value = response
        with patch.object(nvidia_api, "_api_key", return_value="nvapi-test-key"), \
             patch.object(nvidia_api.http.client, "HTTPSConnection", return_value=connection) as connect:
            answer = nvidia_api.generate("hello")

        self.assertEqual(answer, "Safe answer")
        connect.assert_called_once_with(nvidia_api._HOST, timeout=90,
                                        context=unittest.mock.ANY)
        method, path = connection.request.call_args.args[:2]
        request = json.loads(connection.request.call_args.kwargs["body"])
        self.assertEqual((method, path), ("POST", nvidia_api._PATH))
        self.assertEqual(request["model"], nvidia_api._MODEL)
        self.assertEqual(request["messages"], [{"role": "user", "content": "hello"}])
        self.assertEqual(request["max_tokens"], 512)
        self.assertIs(request["stream"], False)
        self.assertEqual(connection.request.call_args.kwargs["headers"]["Authorization"],
                         "Bearer nvapi-test-key")

    def test_missing_key_or_invalid_prompt_never_opens_connection(self):
        with patch.object(nvidia_api, "_api_key", return_value=""), \
             patch.object(nvidia_api.http.client, "HTTPSConnection") as connect:
            with self.assertRaises(nvidia_api.NVIDIAAPIError):
                nvidia_api.generate("hello")
            for prompt in ("", " \n", None, "x" * (nvidia_api._MAX_PROMPT_BYTES + 1)):
                with self.subTest(prompt=repr(prompt)[:20]), self.assertRaises(ValueError):
                    nvidia_api.generate(prompt)
            connect.assert_not_called()

    def test_http_failure_is_fixed_and_does_not_return_response_body(self):
        response = MagicMock()
        response.status = 401
        response.read.return_value = b"nvapi-test-key must remain private"
        connection = MagicMock()
        connection.getresponse.return_value.__enter__.return_value = response
        with patch.object(nvidia_api, "_api_key", return_value="nvapi-test-key"), \
             patch.object(nvidia_api.http.client, "HTTPSConnection", return_value=connection):
            with self.assertRaises(nvidia_api.NVIDIAAPIError) as raised:
                nvidia_api.generate("hello")
        self.assertEqual(str(raised.exception), "NVIDIA API request failed.")
        self.assertNotIn("nvapi-test-key", str(raised.exception))
        response.read.assert_not_called()

    def test_network_error_does_not_expose_transport_details(self):
        connection = MagicMock()
        connection.request.side_effect = OSError("transport exposed nvapi-test-key")
        with patch.object(nvidia_api, "_api_key", return_value="nvapi-test-key"), \
             patch.object(nvidia_api.http.client, "HTTPSConnection", return_value=connection):
            with self.assertRaises(nvidia_api.NVIDIAAPIError) as raised:
                nvidia_api.generate("hello")
        self.assertEqual(str(raised.exception), "NVIDIA API is unavailable or timed out.")
        self.assertNotIn("nvapi-test-key", str(raised.exception))

    def test_invalid_oversized_and_empty_responses_are_fixed_errors(self):
        cases = (
            (b"not-json", "NVIDIA API returned an invalid response."),
            (b"{}", "NVIDIA API returned an invalid response."),
            (json.dumps({"choices": [{"message": {"content": " "}}]}).encode(),
             "NVIDIA API returned an invalid response."),
            (b"x" * (nvidia_api._MAX_RESPONSE_BYTES + 1),
             "NVIDIA API response exceeded the size limit."),
        )
        for body, expected in cases:
            response = MagicMock()
            response.status = 200
            response.read.return_value = body
            connection = MagicMock()
            connection.getresponse.return_value.__enter__.return_value = response
            with self.subTest(expected=expected), \
                 patch.object(nvidia_api, "_api_key", return_value="nvapi-test-key"), \
                 patch.object(nvidia_api.http.client, "HTTPSConnection", return_value=connection):
                with self.assertRaises(nvidia_api.NVIDIAAPIError) as raised:
                    nvidia_api.generate("hello")
                self.assertEqual(str(raised.exception), expected)


if __name__ == "__main__":
    unittest.main()
