import runpy
import unittest
from pathlib import Path


class WindowsProbeTests(unittest.TestCase):
    def setUp(self):
        self.check = runpy.run_path(str(Path(__file__).resolve().parents[1]
                                        / "scripts/windows_probe.py"))["check"]
        self.runtime = dict(state="available", authorized_models=["local"],
                            base_url="http://127.0.0.1:11434")
        self.data = {
            "/health": {"status": "ok"},
            "/v1/runtimes": {"runtimes": {"default": self.runtime}},
            "/api/tags": {"models": [{"name": "local"}]},
            "/api/ps": {"models": [{"name": "local", "size_vram": 1024}]},
        }
        self.lines = []

    def probe(self):
        def get(port, path):
            self.assertEqual(port, 11434 if path.startswith("/api/") else 8765)
            return self.data[path]
        return self.check(get, self.lines.append)

    def test_ready(self):
        self.assertEqual(self.probe(), 0)
        self.assertIn("VRAM", " ".join(self.lines))

    def test_empty_or_wrong_runtime(self):
        self.data["/api/tags"]["models"] = []
        self.assertEqual(self.probe(), 2)
        self.runtime["base_url"] = "http://127.0.0.1:11435"
        self.assertEqual(self.probe(), 1)

    def test_offline_does_not_print_exception(self):
        def offline(port, path):
            raise ConnectionRefusedError("private")
        self.assertEqual(self.check(offline, self.lines.append), 1)
        self.assertNotIn("private", " ".join(self.lines))

    def test_missing_residency_does_not_fail_inventory(self):
        self.data["/api/ps"] = {}
        self.assertEqual(self.probe(), 0)
        self.assertIn("indisponível", " ".join(self.lines))

    def test_ollama_offline(self):
        def offline(port, path):
            if port == 11434:
                raise TimeoutError
            return self.data[path]
        self.assertEqual(self.check(offline, self.lines.append), 1)
        self.assertIn("11434", self.lines[-1])
