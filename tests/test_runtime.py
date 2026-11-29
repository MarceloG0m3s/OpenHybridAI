import unittest

from openhybridai.runtime import OllamaClient


class OllamaClientTests(unittest.TestCase):
    def test_rejects_remote_endpoint(self):
        with self.assertRaises(ValueError):
            OllamaClient("https://example.com")

    def test_accepts_loopback_endpoint(self):
        self.assertEqual(
            OllamaClient("127.0.0.1:11434").base_url,
            "http://127.0.0.1:11434",
        )

    def test_requires_model_and_prompt(self):
        client = OllamaClient()
        with self.assertRaises(ValueError):
            client.generate("", "hello")
        with self.assertRaises(ValueError):
            client.generate("model", " ")


if __name__ == "__main__":
    unittest.main()
