import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from openhybridai.model_catalog import ModelPullManager, catalog, persist_authorized_model


class ModelCatalogTests(unittest.TestCase):
    def setUp(self):
        self.config = {
            "default_runtime": "amd",
            "runtimes": {
                "amd": {"base_url": "http://127.0.0.1:11435", "allowed_models": ["existing:1"]},
                "nvidia": {"base_url": "http://127.0.0.1:11434", "allowed_models": []},
            },
            "routing": {"gpu_pci_addresses": {"amd": "0000:2d:00.0", "nvidia": "0000:04:00.0"}},
        }

    def test_catalog_reports_compatibility_and_never_exposes_pci_address(self):
        statuses = {name: {"state": "available", "models": [], "authorized_models": []}
                    for name in self.config["runtimes"]}
        system = SimpleNamespace(to_dict=lambda: {"gpus": [
            {"pci_address": "0000:2d:00.0", "description": "AMD Radeon RX 6800"},
            {"pci_address": "0000:04:00.0", "description": "NVIDIA RTX 2060"},
        ]})
        readings = {"gpus": [
            {"pci_address": "0000:2d:00.0", "vendor": "amd", "vram_total_bytes": 16 * 1024**3},
            {"pci_address": "0000:04:00.0", "vendor": "nvidia", "vram_total_bytes": 6 * 1024**3},
        ]}
        with patch("openhybridai.model_catalog.probe_runtimes", return_value=statuses), \
                patch("openhybridai.model_catalog.collect_resources", return_value=readings), \
                patch("openhybridai.model_catalog.discover_system", return_value=system):
            result = catalog(self.config)
        qwen = next(model for model in result["models"]
                    if model["alias"] == "qwen3:4b-instruct-2507-q4_K_M")
        by_runtime = {row["runtime"]: row for row in qwen["runtimes"]}
        self.assertEqual(by_runtime["amd"]["compatibility"], "recommended")
        self.assertEqual(by_runtime["nvidia"]["compatibility"], "recommended")
        self.assertEqual(by_runtime["amd"]["gpu_name"], "AMD Radeon RX 6800")
        self.assertTrue(by_runtime["amd"]["authorized"] is False)
        self.assertTrue(all("gpu_pci_address" not in row for model in result["models"]
                            for row in model["runtimes"]))

    def test_ambiguous_or_missing_vram_is_unknown(self):
        with patch("openhybridai.model_catalog.probe_runtimes", return_value={
            "amd": {"state": "available", "models": [], "authorized_models": []},
            "nvidia": {"state": "available", "models": [], "authorized_models": []},
        }), patch("openhybridai.model_catalog.collect_resources", return_value={"gpus": [
            {"vendor": "amd", "vram_total_bytes": 16 * 1024**3},
            {"vendor": "amd", "vram_total_bytes": 8 * 1024**3},
        ]}), patch("openhybridai.model_catalog.discover_system", return_value=SimpleNamespace(
            to_dict=lambda: {"gpus": []})):
            result = catalog(self.config)
        qwen = next(model for model in result["models"]
                    if model["alias"] == "qwen3:4b-instruct-2507-q4_K_M")
        by_runtime = {row["runtime"]: row for row in qwen["runtimes"]}
        self.assertEqual(by_runtime["amd"]["compatibility"], "unknown")
        self.assertEqual(by_runtime["nvidia"]["compatibility"], "unknown")

    def test_allowlist_persistence_accepts_curated_alias_only_and_preserves_other_config(self):
        with tempfile.TemporaryDirectory() as directory:
            config_dir = Path(directory)
            path = config_dir / "config.json"
            original = {"ollama": {"default_runtime": "amd", "runtimes": {
                "amd": {"base_url": "http://127.0.0.1:11435", "allowed_models": ["existing:1"]},
                "nvidia": {"base_url": "http://127.0.0.1:11434", "allowed_models": []}}},
                "concurrency": {"enabled": False}}
            path.write_text(json.dumps(original), encoding="utf-8")
            path.chmod(0o600)
            paths = SimpleNamespace(config_dir=config_dir, require_ready=lambda _section: None)
            persist_authorized_model(paths, self.config, "amd", "qwen3:1.7b-q4_K_M")
            saved = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(saved["concurrency"], {"enabled": False})
            self.assertEqual(saved["ollama"]["runtimes"]["amd"]["allowed_models"],
                             ["existing:1", "qwen3:1.7b-q4_K_M"])
            self.assertEqual(path.stat().st_mode & 0o777, 0o600)
            with self.assertRaises(ValueError):
                persist_authorized_model(paths, self.config, "amd", "arbitrary:tag")

    def test_pull_rejects_unknown_model_before_starting_a_thread(self):
        manager = ModelPullManager(lambda *_args: None)
        with self.assertRaises(ValueError):
            manager.start("amd", "arbitrary:tag", "http://127.0.0.1:11435")

    def test_pull_authorizes_only_after_explicit_success_event(self):
        authorized = []
        manager = ModelPullManager(lambda runtime, alias: authorized.append((runtime, alias)))

        class Response:
            status = 200
            def __init__(self): self.lines = iter([b'{"status":"pulling manifest"}\n', b'{"status":"success"}\n'])
            def readline(self, _size): return next(self.lines, b"")

        class Connection:
            def __init__(self, *_args, **_kwargs): pass
            def request(self, *_args, **_kwargs): pass
            def getresponse(self): return Response()
            def close(self): pass

        class InlineThread:
            def __init__(self, target, args, daemon): self.target, self.args = target, args
            def start(self): self.target(*self.args)

        with patch("openhybridai.model_catalog.http.client.HTTPConnection", Connection), \
                patch("openhybridai.model_catalog.threading.Thread", InlineThread):
            job = manager.start("amd", "qwen3:1.7b-q4_K_M", "http://127.0.0.1:11435")
        self.assertEqual(job["state"], "completed")
        self.assertEqual(len(authorized), 1)

    def test_failed_pull_does_not_authorize_model(self):
        authorized = []
        manager = ModelPullManager(lambda runtime, alias: authorized.append((runtime, alias)))

        class Response:
            status = 200
            def readline(self, _size): return b'{"error":"upstream failure"}\n'

        class Connection:
            def __init__(self, *_args, **_kwargs): pass
            def request(self, *_args, **_kwargs): pass
            def getresponse(self): return Response()
            def close(self): pass

        class InlineThread:
            def __init__(self, target, args, daemon): self.target, self.args = target, args
            def start(self): self.target(*self.args)

        with patch("openhybridai.model_catalog.http.client.HTTPConnection", Connection), \
                patch("openhybridai.model_catalog.threading.Thread", InlineThread):
            job = manager.start("amd", "qwen3:1.7b-q4_K_M", "http://127.0.0.1:11435")
        self.assertEqual(job["state"], "failed")
        self.assertEqual(authorized, [])


if __name__ == "__main__":
    unittest.main()
