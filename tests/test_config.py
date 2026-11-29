import json
import tempfile
import unittest
from pathlib import Path

from openhybridai.config import load_config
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


if __name__ == "__main__":
    unittest.main()
