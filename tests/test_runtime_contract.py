import unittest
from dataclasses import FrozenInstanceError
from unittest.mock import patch

from openhybridai.runtime import OllamaClient, OllamaError, create_runtime
from openhybridai.runtime import DispatchRefused as LegacyDispatchRefused
from openhybridai.runtime_contract import (
    DispatchRefused, RuntimeAdapterError, RuntimeCapabilities,
)


class RuntimeContractTests(unittest.TestCase):
    def test_factory_preserves_ollama_configuration_without_network(self):
        with patch("openhybridai.runtime.http.client.HTTPConnection") as transport:
            client = create_runtime(base_url="127.0.0.1:11435",
                                    allowed_models=["test:tag"], timeout=42)
            transport.assert_not_called()
        self.assertIsInstance(client, OllamaClient)
        self.assertEqual(client.base_url, "http://127.0.0.1:11435")
        self.assertEqual(client.allowed_models, frozenset({"test:tag"}))
        self.assertEqual(client.timeout, 42)
        self.assertIsNone(client.validation_key)
        self.assertEqual(client._key("0.40.19"),
                         "runtime:ollama:http://127.0.0.1:11435:0.40.19")

    def test_unknown_engine_rejected_without_fallback(self):
        with patch("openhybridai.runtime.OllamaClient") as constructor:
            for engine in ("llama.cpp", "unknown", None, True):
                with self.subTest(engine=engine), self.assertRaises(ValueError):
                    create_runtime(engine=engine)
            constructor.assert_not_called()

    def test_factory_preserves_local_only_and_allowlist_validation(self):
        with self.assertRaises(ValueError):
            create_runtime(base_url="http://example.com:80")
        with self.assertRaises(ValueError):
            create_runtime(allowed_models=["test:cloud"])

    def test_capabilities_are_static_immutable_and_not_validation(self):
        client = create_runtime()
        self.assertEqual(client.capabilities, RuntimeCapabilities(True, True, True, True))
        with self.assertRaises(FrozenInstanceError):
            client.capabilities.text_generation = False
        self.assertIsNone(client.validation_key)

    def test_shared_error_and_dispatch_refusal_compatibility(self):
        self.assertIsInstance(OllamaError("failure"), RuntimeAdapterError)
        self.assertIs(LegacyDispatchRefused, DispatchRefused)
        error = DispatchRefused(["fresh_telemetry_expired"])
        self.assertEqual(error.reasons, ["fresh_telemetry_expired"])
        self.assertNotIsInstance(error, RuntimeAdapterError)
