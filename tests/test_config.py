import json
import tempfile
import unittest
from pathlib import Path

from openhybridai.config import load_config, select_runtime, probe_runtimes
from unittest.mock import patch
from openhybridai.runtime import OllamaError
from openhybridai.storage import StoragePaths


class ConfigTests(unittest.TestCase):
    def test_cloud_cannot_be_enabled_in_this_mvp(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            paths = StoragePaths(root / "config", root / "state", root / "assets")
            paths.config_dir.mkdir(parents=True)
            (paths.config_dir / "config.json").write_text(
                json.dumps({"execution": {"cloud_enabled": True, "mode": "hybrid"}}),
                encoding="utf-8",
            )
            config = load_config(paths)
            self.assertFalse(config["execution"]["cloud_enabled"])
            self.assertEqual(config["execution"]["mode"], "local-only")


    def load(self, section):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            paths = StoragePaths(root / "config", root / "state", root / "assets")
            paths.config_dir.mkdir()
            (paths.config_dir / "config.json").write_text(json.dumps({"ollama": section}))
            return load_config(paths)

    def test_legacy_config_is_preserved(self):
        config = self.load({"base_url": "127.0.0.1:11434", "allowed_models": ["qwen:4b"]})
        self.assertEqual(select_runtime(config), ("default", {
            "base_url": "http://127.0.0.1:11434", "allowed_models": ["qwen:4b"]}))
        self.assertTrue(config["legacy_ollama"])

    def test_named_runtimes_and_isolated_allowlists(self):
        config = self.load({"default_runtime": "nvidia", "runtimes": {
            "nvidia": {"base_url": "127.0.0.1:11434", "allowed_models": ["qwen:4b"]},
            "amd": {"base_url": "127.0.0.1:11435"}}})
        self.assertEqual(select_runtime(config)[0], "nvidia")
        self.assertEqual(select_runtime(config, "amd")[1]["allowed_models"], [])
        for invalid in ("missing", "", "http://example.com", [], {}):
            with self.assertRaises(ValueError):
                select_runtime(config, invalid)
        with patch("openhybridai.config.create_runtime") as client:
            client.return_value.status.side_effect = [
                OllamaError("unavailable"), {"state": "available"}]
            statuses = probe_runtimes(config)
        self.assertEqual(statuses["nvidia"]["state"], "unavailable")
        self.assertEqual(statuses["amd"]["state"], "available")

    def test_invalid_named_config_fails_closed(self):
        valid = {"base_url": "127.0.0.1:11434"}
        for section in (
            {"runtimes": {}, "default_runtime": "nvidia"},
            {"runtimes": {"nvidia": valid}, "default_runtime": "missing"},
            {"runtimes": {"nvidia": valid}, "default_runtime": "nvidia", "base_url": "127.0.0.1:11435"},
            {"runtimes": {"nvidia": valid, "amd": valid}, "default_runtime": "nvidia"},
            {"runtimes": {"nvidia": {"base_url": "http://example.com:80"}}, "default_runtime": "nvidia"},
            {"runtimes": {"nvidia": {"base_url": None}}, "default_runtime": "nvidia"},
            {"runtimes": {"bad/name": valid}, "default_runtime": "bad/name"},
            {"runtimes": {"nvidia": {**valid, "allowed_models": ["qwen:cloud"]}}, "default_runtime": "nvidia"},
        ):
            with self.subTest(section=section), self.assertRaises(ValueError):
                self.load(section)


if __name__ == "__main__":
    unittest.main()
