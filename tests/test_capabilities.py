import unittest

from openhybridai.capabilities import CapabilityRegistry, CapabilityState
from openhybridai.models import GPUInfo, SystemInfo


class CapabilityTests(unittest.TestCase):
    def setUp(self):
        self.system = SystemInfo(
            "Linux", "test", "x86_64", "Test CPU", 8, 1024,
            [GPUInfo("AMD", "0000:03:00.0", "0x73bf", "amdgpu", "Test GPU")],
            {"ollama": "/usr/bin/ollama", "rocminfo": "/usr/bin/rocminfo"},
        )

    def test_detected_gpu_is_not_automatically_validated(self):
        registry = CapabilityRegistry.from_discovery(self.system)
        states = {
            item["name"]: item["state"]
            for item in registry.to_dict()["capabilities"]
        }
        self.assertEqual(states["gpu:0000:03:00.0"], CapabilityState.DETECTED.value)
        self.assertEqual(states["tool:rocminfo"], CapabilityState.AVAILABLE.value)

    def test_ollama_requires_successful_inference_to_be_validated(self):
        status = {"state": "available", "version": "0.1", "model_count": 1,
                  "validation_key": "runtime:ollama:http://127.0.0.1:11434:0.1"}
        registry = CapabilityRegistry.from_discovery(self.system, status)
        states = {
            item["name"]: item["state"]
            for item in registry.to_dict()["capabilities"]
        }
        self.assertEqual(states["runtime:ollama"], CapabilityState.AVAILABLE.value)
        validated = CapabilityRegistry.from_discovery(
            self.system, status, {status["validation_key"]}
        )
        states = {
            item["name"]: item["state"]
            for item in validated.to_dict()["capabilities"]
        }
        self.assertEqual(states["runtime:ollama"], CapabilityState.VALIDATED.value)


    def test_named_runtime_validation_is_independent(self):
        key = "runtime:ollama:http://127.0.0.1:11434:0.40.19"
        statuses = {
            "nvidia": {"state": "available", "validation_key": key},
            "amd": {"state": "available", "validation_key": "runtime:ollama:http://127.0.0.1:11435:0.40.19"},
            "offline": {"state": "unavailable", "validation_key": key},
        }
        registry = CapabilityRegistry.from_discovery(
            self.system, validated_backends={key}, runtime_statuses=statuses)
        states = {item["name"]: item["state"] for item in registry.to_dict()["capabilities"]}
        self.assertEqual(states["runtime:ollama:nvidia"], "validated")
        self.assertEqual(states["runtime:ollama:amd"], "available")
        self.assertEqual(states["runtime:ollama:offline"], "detected")


if __name__ == "__main__":
    unittest.main()
