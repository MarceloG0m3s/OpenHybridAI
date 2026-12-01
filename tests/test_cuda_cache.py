import os
import subprocess
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from openhybridai.cuda_cache import CACHE_MAX_BYTES, CudaCacheError, cache_arguments
from openhybridai.lifecycle import LlamaServerSpec
from openhybridai.storage import StoragePaths


class CudaCacheTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.paths = StoragePaths(self.root / "config", self.root / "state", self.root / "assets")
        self.paths.state_dir.mkdir()
        self.spec = LlamaServerSpec("a" * 64, str(self.paths.assets_dir / "model.gguf"),
                                   "b" * 64, "qwen:4b", "cuda",
                                   "GPU-12345678-abcd-abcd-abcd-123456789abc",
                                   "b12843-918fe468d")
        self.driver = self.enterContext(patch("openhybridai.cuda_cache.subprocess.run"))
        self.driver.return_value.stdout = self.spec.device + ", 620.73.04\n"
        self.disk = self.enterContext(patch("openhybridai.cuda_cache.shutil.disk_usage",
                                            return_value=SimpleNamespace(free=10 * 1024**3)))

    def prepare(self, spec=None, paths=None):
        return cache_arguments(spec or self.spec, paths or self.paths)

    def directory(self, args):
        mount = args[args.index("-v") + 1]
        self.assertTrue(mount.endswith(":/cuda-cache:rw"))
        return Path(mount.removesuffix(":/cuda-cache:rw"))

    def test_private_fixed_mount_and_reuse(self):
        args = self.prepare()
        directory = self.directory(args)
        self.assertEqual(directory.parent, self.paths.state_dir / "cuda-cache")
        self.assertEqual(directory.stat().st_mode & 0o777, 0o700)
        self.assertEqual(directory.parent.stat().st_mode & 0o777, 0o700)
        self.assertEqual(args, ["--env", "CUDA_CACHE_DISABLE=0", "--env",
                               "CUDA_CACHE_PATH=/cuda-cache", "--env",
                               "CUDA_CACHE_MAXSIZE=" + str(CACHE_MAX_BYTES),
                               "-v", str(directory) + ":/cuda-cache:rw"])
        entry = directory / "compiled"
        entry.write_bytes(b"trusted cache")
        self.assertEqual(self.prepare(), args)
        self.assertEqual(entry.read_bytes(), b"trusted cache")
        self.driver.assert_called_with(
            ["nvidia-smi", "--query-gpu=uuid,driver_version", "--format=csv,noheader,nounits",
             "--id=" + self.spec.device], capture_output=True, text=True, timeout=5, check=True)

    def test_distinct_driver_image_build_and_device_namespaces(self):
        initial = self.directory(self.prepare())
        self.driver.return_value.stdout = self.spec.device + ", 621.01\n"
        driver = self.directory(self.prepare())
        image = self.directory(self.prepare(replace(self.spec, image_id="c" * 64)))
        build = self.directory(self.prepare(replace(self.spec, expected_build="b12844-918fe468d")))
        other = replace(self.spec, device="GPU-abcdef12-abcd-abcd-abcd-123456789abc")
        self.driver.return_value.stdout = other.device + ", 621.01\n"
        gpu = self.directory(self.prepare(other))
        self.assertEqual(len({initial, driver, image, build, gpu}), 5)
        self.assertTrue(initial.is_dir())

    def test_rejects_vulkan_without_query_or_directory(self):
        with self.assertRaises(CudaCacheError):
            self.prepare(replace(self.spec, backend="vulkan", device="0000:2d:00.0"))
        self.driver.assert_not_called()
        self.assertFalse((self.paths.state_dir / "cuda-cache").exists())

    def test_invalid_driver_or_unavailable_query(self):
        for stdout in ("", "wrong, 620.73.04", self.spec.device + ", unknown",
                       self.spec.device + ", 620.73.04\n" + self.spec.device + ", 620.73.04"):
            self.driver.return_value.stdout = stdout
            with self.subTest(stdout=stdout), self.assertRaises(CudaCacheError):
                self.prepare()
        self.driver.side_effect = subprocess.TimeoutExpired("nvidia-smi", 5)
        with self.assertRaises(CudaCacheError):
            self.prepare()
        self.assertFalse((self.paths.state_dir / "cuda-cache").exists())

    def test_insufficient_disk_does_not_create_cache(self):
        self.disk.return_value.free = 1024**3
        with self.assertRaises(CudaCacheError):
            self.prepare()
        self.assertFalse((self.paths.state_dir / "cuda-cache").exists())

    def test_refuse_public_root_and_leaf(self):
        root = self.paths.state_dir / "cuda-cache"
        root.mkdir(mode=0o755)
        with self.assertRaises(CudaCacheError):
            self.prepare()
        root.chmod(0o700)
        directory = self.directory(self.prepare())
        directory.chmod(0o755)
        with self.assertRaises(CudaCacheError):
            self.prepare()

    def test_refuse_symlink_root_and_leaf(self):
        root = self.paths.state_dir / "cuda-cache"
        outside = self.root / "outside"
        outside.mkdir(mode=0o700)
        root.symlink_to(outside, target_is_directory=True)
        with self.assertRaises(CudaCacheError):
            self.prepare()
        self.assertEqual(list(outside.iterdir()), [])
        root.unlink()
        directory = self.directory(self.prepare())
        directory.rmdir()
        directory.symlink_to(outside, target_is_directory=True)
        with self.assertRaises(CudaCacheError):
            self.prepare()

    def test_refuse_symlink_state_directory(self):
        link = self.root / "state-link"
        link.symlink_to(self.paths.state_dir, target_is_directory=True)
        with self.assertRaises(CudaCacheError):
            self.prepare(paths=replace(self.paths, state_dir=link))

    def test_refuse_unsafe_entries_without_deletion(self):
        directory = self.directory(self.prepare())
        outside = self.root / "outside"
        outside.write_bytes(b"preserve")
        entry = directory / "entry"
        for create in (lambda: entry.symlink_to(outside),
                       lambda: os.link(outside, entry),
                       lambda: os.mkfifo(entry),
                       lambda: (entry.write_bytes(b"bad"), entry.chmod(0o666))):
            create()
            with self.assertRaises(CudaCacheError):
                self.prepare()
            self.assertTrue(entry.exists() or entry.is_symlink())
            entry.unlink()
        self.assertEqual(outside.read_bytes(), b"preserve")

    def test_guard_failure_prevents_driver_and_cache_access(self):
        paths = SimpleNamespace(state_dir=self.paths.state_dir,
                                require_ready=Mock(side_effect=RuntimeError("mount unavailable")))
        with self.assertRaises(RuntimeError):
            self.prepare(paths=paths)
        self.driver.assert_not_called()
        self.assertFalse((self.paths.state_dir / "cuda-cache").exists())
