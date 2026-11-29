import tempfile
import unittest
from pathlib import Path

from openhybridai.storage import StoragePaths


class StorageTests(unittest.TestCase):
    def test_defaults_are_user_scoped_and_external_disk_is_optional(self):
        with tempfile.TemporaryDirectory() as temporary:
            home = Path(temporary)
            paths = StoragePaths.from_environment(environ={}, home=home)
            self.assertEqual(paths.config_dir, home / ".config/openhybridai")
            self.assertEqual(paths.state_dir, home / ".local/state/openhybridai")
            self.assertEqual(paths.assets_dir, home / ".local/share/openhybridai/assets")
            self.assertFalse(paths.status()["external_storage_required"])

    def test_paths_can_be_changed_for_a_later_volume(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            paths = StoragePaths.from_environment(
                {
                    "OPENHYBRIDAI_CONFIG_DIR": str(root / "cfg"),
                    "OPENHYBRIDAI_STATE_DIR": str(root / "volume/state"),
                    "OPENHYBRIDAI_ASSETS_DIR": str(root / "volume/assets"),
                },
                home=root,
            )
            paths.ensure_directories()
            self.assertTrue((root / "volume/state").is_dir())
            self.assertTrue((root / "volume/assets").is_dir())


if __name__ == "__main__":
    unittest.main()
