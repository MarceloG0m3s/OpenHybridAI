import contextlib
import io
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from openhybridai.api import make_server
from openhybridai.cli import main
from openhybridai.config import load_config
from openhybridai.state import StateStore
from openhybridai.storage import StoragePaths
from openhybridai.storage_guard import MountRequirement, StorageGuardError, check_location


class GuardTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.mount = self.root / "disk"
        self.mount.mkdir()
        self.path = self.mount / "state"
        self.requirement = MountRequirement(self.mount, "expected-uuid")

    def test_valid_mount(self):
        with patch("openhybridai.storage_guard._find_mount",
                   return_value=(self.mount, "EXPECTED-UUID", {"rw"})):
            check_location(self.path, self.requirement)
        self.assertFalse(self.path.exists())

    def test_missing_mount_blocks_creation(self):
        paths = StoragePaths(self.root / "config", self.path, self.root / "assets",
                             {"state": self.requirement})
        with patch("openhybridai.storage_guard._find_mount",
                   side_effect=StorageGuardError("missing")):
            with self.assertRaises(StorageGuardError):
                paths.ensure_directories()
            self.assertFalse(paths.status()["ready"])
        self.assertFalse(self.path.exists())
        self.assertFalse(paths.config_dir.exists())

    def test_wrong_uuid(self):
        with patch("openhybridai.storage_guard._find_mount",
                   return_value=(self.mount, "wrong", {"rw"})):
            with self.assertRaisesRegex(StorageGuardError, "mismatch"):
                check_location(self.path, self.requirement)

    def test_read_only_mount(self):
        with patch("openhybridai.storage_guard._find_mount",
                   return_value=(self.mount, "expected-uuid", {"ro"})):
            with self.assertRaisesRegex(StorageGuardError, "read-write"):
                check_location(self.path, self.requirement)

    def test_permissions(self):
        with patch("openhybridai.storage_guard._find_mount",
                   return_value=(self.mount, "expected-uuid", {"rw"})), \
             patch("openhybridai.storage_guard.os.access", return_value=False):
            with self.assertRaisesRegex(StorageGuardError, "permissions"):
                check_location(self.path, self.requirement)

    def test_nested_mount(self):
        with patch("openhybridai.storage_guard._find_mount", side_effect=[
            (self.mount, "expected-uuid", {"rw"}),
            (self.path, "other", {"rw"}),
        ]):
            with self.assertRaisesRegex(StorageGuardError, "not on required mount"):
                check_location(self.path, self.requirement)

    def test_symlink_escape(self):
        self.path.symlink_to(self.root, target_is_directory=True)
        with self.assertRaisesRegex(StorageGuardError, "outside required mount"):
            check_location(self.path, self.requirement)

    def test_external_path_without_requirement_is_blocked(self):
        home = self.root / "home"
        home.mkdir()
        paths = StoragePaths.from_environment(
            {"OPENHYBRIDAI_STATE_DIR": str(self.path)}, home=home
        )
        with self.assertRaisesRegex(StorageGuardError, "requires a mountpoint and UUID"):
            paths.require_ready("state")

    def test_invalid_configuration(self):
        for raw in ("{", "[]", "{}", '{"state": {"mountpoint": "/disk"}}'):
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                StoragePaths.from_environment({"OPENHYBRIDAI_STORAGE_GUARDS": raw})

    def test_missing_findmnt_fails_closed(self):
        with patch("openhybridai.storage_guard.subprocess.run",
                   side_effect=FileNotFoundError):
            with self.assertRaisesRegex(StorageGuardError, "findmnt"):
                check_location(self.path, self.requirement)

    def test_config_load_does_not_fall_back(self):
        paths = StoragePaths(self.path, self.root / "state", self.root / "assets",
                             {"config": self.requirement})
        with patch("openhybridai.storage_guard._find_mount",
                   side_effect=StorageGuardError("missing")):
            with self.assertRaises(StorageGuardError):
                load_config(paths)

    def test_service_and_inference_block_before_side_effects(self):
        paths = StoragePaths(self.root / "config", self.path, self.root / "assets",
                             {"state": self.requirement})
        with patch("openhybridai.storage_guard._find_mount",
                   side_effect=StorageGuardError("missing")), \
             patch("openhybridai.api.StoragePaths.from_environment", return_value=paths), \
             patch("openhybridai.cli.create_runtime") as client, \
             contextlib.redirect_stderr(io.StringIO()):
            with self.assertRaises(StorageGuardError):
                make_server()
            self.assertEqual(main(["ollama", "run", "--model", "test", "--prompt", "test"]), 1)
            client.assert_not_called()
        self.assertFalse(self.path.exists())

    def test_state_rechecks_before_write(self):
        paths = StoragePaths(self.root / "config", self.path, self.root / "assets",
                             {"state": self.requirement})
        with patch("openhybridai.storage_guard._find_mount",
                   return_value=(self.mount, "expected-uuid", {"rw"})):
            store = StateStore(self.path / "test.sqlite3", guard=lambda: paths.require_ready("state"))
        with patch("openhybridai.storage_guard._find_mount",
                   side_effect=StorageGuardError("missing")):
            with self.assertRaises(StorageGuardError):
                store.record_event("test", "completed")
        self.assertEqual(StateStore(self.path / "test.sqlite3").recent_events(), [])

    def test_status_does_not_create_directories(self):
        paths = StoragePaths(self.root / "config", self.path, self.root / "assets",
                             {"state": self.requirement})
        with patch("openhybridai.storage_guard._find_mount",
                   side_effect=StorageGuardError("missing")), \
             patch("openhybridai.cli.StoragePaths.from_environment", return_value=paths), \
             contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(main(["storage", "status"]), 1)
        self.assertFalse(json.loads(output.getvalue())["ready"])
        self.assertFalse(self.path.exists())


if __name__ == "__main__":
    unittest.main()
