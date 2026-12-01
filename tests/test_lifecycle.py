import hashlib
import json
import stat
import subprocess
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from openhybridai.lifecycle import LlamaServerManager, LlamaServerSpec, LifecycleError
from openhybridai.runtime_contract import DispatchRefused, RuntimeAdapterError


CID = "b" * 64
BUILD = "b12843-918fe468d"


class LifecycleTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name).resolve()
        self.assets = root / "assets"
        self.assets.mkdir()
        self.runtime = root / "runtime"
        self.runtime.mkdir(mode=0o700)
        model = self.assets / "blob"
        model.write_bytes(b"GGUFtest")
        self.spec = LlamaServerSpec(
            "a" * 64, str(model), hashlib.sha256(model.read_bytes()).hexdigest(),
            "qwen:4b", "cuda", "GPU-12345678-abcd-abcd-abcd-123456789abc", BUILD,
        )
        self.paths = SimpleNamespace(assets_dir=self.assets, require_ready=Mock())
        self.manager = LlamaServerManager(self.spec, self.paths, runtime_dir=self.runtime)
        self.events = []
        self.exists = False
        self.running = False
        self.foreign = False
        self.remove_fails = False
        self.client = Mock()
        self.client.status.return_value = {"version": BUILD, "state": "available"}
        self.client.generate.side_effect = self.generate
        p = patch("openhybridai.lifecycle.create_runtime", return_value=self.client)
        self.factory = p.start()
        self.addCleanup(p.stop)
        p = patch.object(self.manager, "_podman", side_effect=self.podman)
        self.command = p.start()
        self.addCleanup(p.stop)

    def podman(self, *args, **kwargs):
        self.events.append(args)
        if args[0] == "info":
            return SimpleNamespace(stdout="true\n", returncode=0)
        if args[:2] == ("image", "exists"):
            return SimpleNamespace(stdout="", returncode=0)
        if args[0] == "create":
            self.exists = True
        elif args[:2] == ("container", "exists"):
            return SimpleNamespace(stdout="", returncode=0 if self.exists else 1)
        elif args[:2] == ("container", "inspect"):
            return SimpleNamespace(stdout=json.dumps([{
                "Id": CID, "Config": {"Labels": {"io.openhybridai.lifecycle":
                    "foreign" if self.foreign else self.manager._token}},
                "State": {"Running": self.running}}]), returncode=0)
        elif args[0] == "start":
            self.running = True
        elif args[0] == "rm":
            if self.remove_fails:
                raise LifecycleError("remove failed")
            self.assertEqual(args[-1], CID)
            self.exists = self.running = False
        else:
            self.fail("Unexpected command: " + str(args))
        return SimpleNamespace(stdout=CID, returncode=0)

    def generate(self, model, prompt, *, before_send):
        before_send()
        return "OK"

    def start(self):
        return self.manager.start(before_start=lambda: self.events.append(("authorize_start",)))

    def test_start_generate_stop(self):
        self.assertEqual(self.start()["version"], BUILD)
        self.assertEqual(self.manager.state, "ready")
        create = next(e for e in self.events if e[0] == "create")
        self.assertIn("--pull=never", create)
        self.assertIn("--network=none", create)
        self.assertIn("--offline", create)
        self.assertIn(self.spec.model_file + ":/models/model.gguf:ro", create)
        self.assertIn("nvidia.com/gpu=" + self.spec.device, create)
        self.assertEqual(self.events[self.events.index(("authorize_start",)) + 1], ("start", CID))
        hook = Mock()
        self.assertEqual(self.manager.generate("hello", before_send=hook), "OK")
        hook.assert_called_once_with()
        self.assertTrue(self.factory.call_args.kwargs["socket_path"].endswith("/llama.sock"))
        self.manager.stop()
        self.assertEqual(self.manager.state, "stopped")
        self.assertFalse(self.exists)
        self.assertEqual(list(self.runtime.iterdir()), [])
        self.manager.stop()

    def test_spec_rejects_unpinned_image_and_invalid_device(self):
        for fields in ({"image_id": "latest"}, {"model_sha256": "invalid"},
                       {"backend": "vulkan"}, {"device": "all"},
                       {"model_file": "../model"}, {"expected_build": "unknown"}):
            with self.subTest(fields=fields), self.assertRaises(ValueError):
                replace(self.spec, **fields)

    def test_digest_mismatch_never_creates(self):
        Path(self.spec.model_file).write_bytes(b"GGUFchanged")
        with self.assertRaises(LifecycleError):
            self.start()
        self.command.assert_not_called()
        self.assertEqual(self.manager.state, "stopped")

    def test_start_refusal_removes_created_container_without_start(self):
        with self.assertRaises(DispatchRefused):
            self.manager.start(before_start=Mock(side_effect=DispatchRefused(["guard"])))
        self.assertFalse(any(e[0] == "start" for e in self.events))
        self.assertFalse(self.exists)
        self.assertEqual(self.manager.state, "stopped")

    def test_wrong_build_cleans_up(self):
        self.client.status.return_value = {"version": "b999-abcdef", "state": "available"}
        with self.assertRaises(LifecycleError):
            self.start()
        self.assertFalse(self.exists)
        self.assertEqual(self.manager.state, "stopped")

    def test_foreign_label_never_removed(self):
        self.foreign = True
        with self.assertRaises(LifecycleError):
            self.start()
        self.assertFalse(any(e[0] in {"start", "rm"} for e in self.events))
        self.assertEqual(self.manager.state, "cleanup_failed")
        with self.assertRaises(LifecycleError):
            self.start()

    def test_cleanup_failure_blocks_restart_until_stop_succeeds(self):
        self.start()
        self.remove_fails = True
        with self.assertRaises(LifecycleError):
            self.manager.stop()
        self.assertEqual(self.manager.state, "cleanup_failed")
        with self.assertRaises(LifecycleError):
            self.start()
        self.remove_fails = False
        self.manager.stop()
        self.assertEqual(self.manager.state, "stopped")

    def test_dispatch_failure_latches_until_stop(self):
        self.start()

        def fail(model, prompt, *, before_send):
            before_send()
            raise RuntimeAdapterError("transport uncertain")

        self.client.generate.side_effect = fail
        with self.assertRaises(RuntimeAdapterError):
            self.manager.generate("hello", before_send=Mock())
        self.assertEqual(self.manager.state, "execution_uncertain")
        with self.assertRaises(LifecycleError):
            self.manager.generate("again", before_send=Mock())
        self.manager.stop()
        self.assertEqual(self.manager.state, "stopped")

    def test_dispatch_refusal_does_not_latch(self):
        self.start()
        with self.assertRaises(DispatchRefused):
            self.manager.generate("hello", before_send=Mock(
                side_effect=DispatchRefused(["guard"])))
        self.assertEqual(self.manager.state, "ready")
        self.manager.stop()

    def test_double_start_and_missing_hooks_rejected(self):
        with self.assertRaises(ValueError):
            self.manager.start(before_start=None)
        self.start()
        with self.assertRaises(LifecycleError):
            self.start()
        with self.assertRaises(ValueError):
            self.manager.generate("hello", before_send=None)
        self.client.generate.assert_not_called()
        self.manager.stop()

    def test_private_directory_required(self):
        self.runtime.chmod(0o755)
        with self.assertRaises(LifecycleError):
            self.start()
        self.command.assert_not_called()
        self.assertEqual(self.manager.state, "stopped")

    def test_readiness_timeout_cleans_up(self):
        self.client.status.side_effect = RuntimeAdapterError("loading")
        with patch("openhybridai.lifecycle.time.monotonic", side_effect=[0, 241]):
            with self.assertRaises(LifecycleError):
                self.start()
        self.assertFalse(self.exists)
        self.assertEqual(self.manager.state, "stopped")

    def test_create_failure_after_creation_attempt_is_cleaned(self):
        def partial(*args, **kwargs):
            result = self.podman(*args, **kwargs)
            if args[0] == "create":
                raise LifecycleError("create outcome unknown")
            return result

        self.command.side_effect = partial
        with self.assertRaises(LifecycleError):
            self.start()
        self.assertFalse(self.exists)
        self.assertEqual(self.manager.state, "stopped")

    def test_vulkan_spec_and_device_selection(self):
        self.manager.spec = replace(self.spec, backend="vulkan", device="0000:2d:00.0")
        real_resolve = Path.resolve
        real_stat = Path.stat

        def resolve(path, *args, **kwargs):
            if str(path) == "/dev/dri/by-path/pci-0000:2d:00.0-render":
                return Path("/dev/dri/renderD128")
            return real_resolve(path, *args, **kwargs)

        def stat_path(path, *args, **kwargs):
            if str(path) == "/dev/dri/renderD128":
                return SimpleNamespace(st_mode=stat.S_IFCHR)
            return real_stat(path, *args, **kwargs)

        with patch.object(Path, "resolve", resolve), patch.object(Path, "stat", stat_path), \
                patch("openhybridai.lifecycle.os.access", return_value=True):
            self.start()
        create = next(e for e in self.events if e[0] == "create")
        self.assertIn("/dev/dri/renderD128", create)
        self.assertIn("keep-groups", create)
        self.assertIn("Vulkan0", create)
        self.manager.stop()

    def test_unexpected_directory_entry_not_deleted(self):
        self.start()
        entry = self.manager._directory / "unexpected"
        entry.write_text("preserve", encoding="utf-8")
        with self.assertRaises(LifecycleError):
            self.manager.stop()
        self.assertEqual(entry.read_text(encoding="utf-8"), "preserve")
        self.assertEqual(self.manager.state, "cleanup_failed")
        entry.unlink()
        self.manager.stop()

    def test_podman_command_is_local_and_bounded(self):
        with patch("openhybridai.lifecycle.subprocess.run") as run:
            run.return_value = SimpleNamespace(returncode=0)
            LlamaServerManager._podman(self.manager, "info", timeout=7)
            run.assert_called_once_with(
                ["podman", "--remote=false", "info"], capture_output=True,
                text=True, timeout=7, check=False)
            run.side_effect = subprocess.TimeoutExpired("podman", 7)
            with self.assertRaises(LifecycleError):
                LlamaServerManager._podman(self.manager, "info", timeout=7)

    def test_cuda_cache_disabled_by_default(self):
        with patch("openhybridai.lifecycle.cache_arguments") as cache:
            self.start()
            cache.assert_not_called()
            create = next(e for e in self.events if e[0] == "create")
            self.assertNotIn("CUDA_CACHE_PATH=/cuda-cache", create)
            self.manager.stop()

    def test_enabled_cache_mount_preserved_across_stop(self):
        directory = self.assets.parent / "private-cache"
        directory.mkdir(mode=0o700)
        entry = directory / "compiled"
        entry.write_bytes(b"compiled")
        self.manager.cuda_cache_enabled = True
        with patch("openhybridai.lifecycle.cache_arguments",
                   return_value=["--env", "CUDA_CACHE_PATH=/cuda-cache",
                                 "-v", str(directory) + ":/cuda-cache:rw"]) as cache:
            for _ in range(2):
                self.start()
                self.manager.stop()
            self.assertEqual(cache.call_count, 2)
        self.assertEqual(entry.read_bytes(), b"compiled")
        creates = [e for e in self.events if e[0] == "create"]
        self.assertEqual(len(creates), 2)
        for create in creates:
            self.assertIn(str(directory) + ":/cuda-cache:rw", create)
            self.assertLess(create.index("CUDA_CACHE_PATH=/cuda-cache"),
                            create.index(self.spec.image_id))

    def test_cache_failure_never_creates_container(self):
        self.manager.cuda_cache_enabled = True
        with patch("openhybridai.lifecycle.cache_arguments",
                   side_effect=RuntimeAdapterError("unsafe cache")):
            with self.assertRaises(RuntimeAdapterError):
                self.start()
        self.assertFalse(any(e[0] in {"create", "start"} for e in self.events))
        self.assertEqual(self.manager.state, "stopped")

    def test_invalid_cache_opt_in_rejected_by_constructor(self):
        for spec, enabled in ((self.spec, 1),
                              (replace(self.spec, backend="vulkan", device="0000:2d:00.0"), True)):
            with self.assertRaises(ValueError):
                LlamaServerManager(spec, self.paths, runtime_dir=self.runtime,
                                   cuda_cache_enabled=enabled)
