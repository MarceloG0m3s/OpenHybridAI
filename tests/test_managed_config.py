import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from openhybridai.config import (
    load_config, select_runtime, probe_runtimes,
    select_managed_runtime, create_managed_runtime,
)
from openhybridai.lifecycle import LlamaServerManager
from openhybridai.storage import StoragePaths


class ManagedConfigTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name).resolve()
        self.paths = StoragePaths(root / "config", root / "state", root / "assets")
        self.paths.config_dir.mkdir()
        self.cuda = {
            "engine": "llama.cpp",
            "image_id": "a" * 64,
            "model_file": str(self.paths.assets_dir / "model.gguf"),
            "model_sha256": "b" * 64,
            "model_alias": "qwen:4b",
            "backend": "cuda",
            "device": "GPU-12345678-abcd-abcd-abcd-123456789abc",
            "expected_build": "b12843-918fe468d",
            "gpu_pci_address": "0000:04:00.0",
        }
        self.vulkan = {**self.cuda, "image_id": "c" * 64, "backend": "vulkan",
                       "device": "0000:2d:00.0", "gpu_pci_address": "0000:2D:00.0",
                       "startup_timeout": 180}
        self.ollama = {"default_runtime": "nvidia", "runtimes": {
            "nvidia": {"base_url": "127.0.0.1:11434", "allowed_models": ["qwen:4b"]},
            "amd": {"base_url": "127.0.0.1:11435", "allowed_models": ["qwen:4b"]},
        }}
        self.routing = {"gpu_pci_addresses": {
            "nvidia": "0000:04:00.0", "amd": "0000:2d:00.0"}}

    def load(self, section, **extra):
        data = {"ollama": self.ollama, "routing": self.routing,
                "managed_runtimes": section, **extra}
        (self.paths.config_dir / "config.json").write_text(json.dumps(data))
        return load_config(self.paths)

    def test_missing_config_preserves_legacy_defaults(self):
        config = load_config(self.paths)
        self.assertTrue(config["legacy_ollama"])
        self.assertEqual(config["managed_runtimes"], {})
        self.assertEqual(select_runtime(config)[0], "default")
        self.assertFalse(config["execution"]["cloud_enabled"])

    def test_mixed_catalog_does_not_change_existing_configuration(self):
        baseline = self.load({})
        config = self.load({"llama-nvidia": self.cuda, "llama-amd": self.vulkan})
        self.assertEqual({k: v for k, v in config.items() if k != "managed_runtimes"},
                         {k: v for k, v in baseline.items() if k != "managed_runtimes"})
        self.assertEqual(config["managed_runtimes"]["llama-nvidia"]["startup_timeout"], 240)
        self.assertEqual(config["managed_runtimes"]["llama-amd"]["gpu_pci_address"], "0000:2d:00.0")
        self.assertEqual(config["managed_runtimes"]["llama-amd"]["startup_timeout"], 180)
        self.assertEqual(json.loads(json.dumps(config)), config)

    def test_no_hardware_or_process_access_on_load_or_construction(self):
        with patch("openhybridai.lifecycle.subprocess.run") as command, \
                patch("openhybridai.lifecycle.hashlib.file_digest") as digest, \
                patch.object(LlamaServerManager, "start") as start:
            config = self.load({"llama-amd": self.vulkan})
            manager = create_managed_runtime(config, "llama-amd", self.paths,
                                             runtime_dir=self.paths.state_dir)
            self.assertIsInstance(manager, LlamaServerManager)
            self.assertEqual(manager.state, "stopped")
            self.assertIsNone(manager.container_name)
            self.assertEqual(manager.spec.device, "0000:2d:00.0")
            self.assertEqual(manager.startup_timeout, 180)
            command.assert_not_called()
            digest.assert_not_called()
            start.assert_not_called()

    def test_public_select_and_probe_are_ollama_only(self):
        config = self.load({"llama-amd": self.vulkan})
        with self.assertRaises(ValueError):
            select_runtime(config, "llama-amd")
        with patch("openhybridai.config.create_runtime") as factory:
            factory.return_value.status.return_value = {"state": "available"}
            self.assertEqual(set(probe_runtimes(config)), {"nvidia", "amd"})
            self.assertEqual(factory.call_count, 2)
            for call in factory.call_args_list:
                self.assertNotIn("engine", call.kwargs)
        name, settings = select_managed_runtime(config, "llama-amd")
        self.assertEqual(name, "llama-amd")
        settings["engine"] = "wrong"
        self.assertEqual(config["managed_runtimes"][name]["engine"], "llama.cpp")
        for name in (None, "", "amd", [], {}):
            with self.assertRaises(ValueError):
                select_managed_runtime(config, name)

    def test_invalid_catalog_and_names_rejected(self):
        for section in (None, [], "wrong", {"amd": self.cuda},
                        {"bad/name": self.cuda}, {"x": None},
                        {f"runtime-{i}": self.cuda for i in range(9)}):
            with self.subTest(section=section), self.assertRaises(ValueError):
                self.load(section)

    def test_unknown_or_missing_fields_and_unsafe_options_rejected(self):
        for fields in (
            {"engine": "ollama"}, {"engine": "cloud"}, {"base_url": "http://example.com"},
            {"socket_path": "/tmp/server.sock"}, {"auto_start": True},
            {"network": "host"}, {"args": ["--agent"]}, {"keep_alive_seconds": 20},
            {"image_id": "latest"}, {"model_sha256": "invalid"},
            {"model_alias": "test:cloud"}, {"expected_build": "unknown"},
            {"device": "all"}, {"gpu_pci_address": "bad"},
            {"startup_timeout": True}, {"startup_timeout": 0}, {"startup_timeout": 601},
            {"startup_timeout": "240"},
        ):
            with self.subTest(fields=fields), self.assertRaises(ValueError):
                self.load({"llama-nvidia": {**self.cuda, **fields}})
        for key in self.cuda:
            with self.subTest(missing=key), self.assertRaises(ValueError):
                self.load({"llama-nvidia": {k: v for k, v in self.cuda.items() if k != key}})

    def test_outside_assets_and_vulkan_mismatch_rejected(self):
        for model_file in ("relative.gguf", str(self.paths.assets_dir.parent / "other.gguf"),
                           str(self.paths.assets_dir), str(self.paths.assets_dir) + "/../other.gguf"):
            with self.subTest(model_file=model_file), self.assertRaises(ValueError):
                self.load({"llama-nvidia": {**self.cuda, "model_file": model_file}})
        with self.assertRaises(ValueError):
            self.load({"llama-amd": {**self.vulkan, "gpu_pci_address": "0000:04:00.0"}})

    def test_duplicate_managed_devices_and_pci_rejected(self):
        for second in ({**self.cuda, "gpu_pci_address": "0000:05:00.0"},
                       {**self.cuda, "device": "GPU-abcdef12-abcd-abcd-abcd-123456789abc"}):
            with self.subTest(second=second), self.assertRaises(ValueError):
                self.load({"first": self.cuda, "second": second})

    def test_managed_runtime_cannot_enter_public_routing_or_default(self):
        with self.assertRaises(ValueError):
            self.load({"llama-amd": self.vulkan}, routing={"gpu_pci_addresses": {
                "llama-amd": "0000:2d:00.0"}})
        with self.assertRaises(ValueError):
            self.load({"llama-amd": self.vulkan},
                      ollama={**self.ollama, "default_runtime": "llama-amd"})

    def test_legacy_ollama_with_managed_catalog(self):
        config = self.load({"llama-amd": self.vulkan},
                           ollama={"base_url": "127.0.0.1:11434", "allowed_models": ["qwen:4b"]},
                           routing={})
        self.assertTrue(config["legacy_ollama"])
        self.assertEqual(select_runtime(config)[0], "default")
        self.assertEqual(set(config["managed_runtimes"]), {"llama-amd"})

    def test_cuda_cache_opt_in_is_lazy_and_defaults_off(self):
        baseline = self.load({"llama-nvidia": self.cuda, "llama-amd": self.vulkan})
        self.assertFalse(baseline["managed_runtimes"]["llama-nvidia"]["cuda_cache_enabled"])
        self.assertFalse(baseline["managed_runtimes"]["llama-amd"]["cuda_cache_enabled"])
        with patch("openhybridai.lifecycle.cache_arguments") as cache:
            config = self.load({"llama-nvidia": {**self.cuda, "cuda_cache_enabled": True}})
            manager = create_managed_runtime(config, "llama-nvidia", self.paths,
                                             runtime_dir=self.paths.state_dir)
            self.assertTrue(manager.cuda_cache_enabled)
            self.assertEqual(manager.state, "stopped")
            cache.assert_not_called()
        self.assertFalse((self.paths.state_dir / "cuda-cache").exists())

    def test_cuda_cache_rejects_unsafe_options(self):
        for settings in ({**self.cuda, "cuda_cache_enabled": 1},
                         {**self.cuda, "cuda_cache_enabled": "true"},
                         {**self.vulkan, "cuda_cache_enabled": True},
                         {**self.cuda, "cuda_cache_path": "/tmp/other"},
                         {**self.cuda, "cuda_cache_maxsize": 1}):
            with self.subTest(settings=settings), self.assertRaises(ValueError):
                self.load({"managed": settings})
