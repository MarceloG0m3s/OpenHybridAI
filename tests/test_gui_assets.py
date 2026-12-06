import re
import unittest
from pathlib import Path


GUI_DIR = Path(__file__).parents[1] / "src" / "openhybridai" / "gui"


class GUIAssetContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.html = (GUI_DIR / "index.html").read_text(encoding="utf-8")
        cls.script = (GUI_DIR / "app.js").read_text(encoding="utf-8")
        cls.styles = (GUI_DIR / "app.css").read_text(encoding="utf-8")

    def test_gui_uses_only_same_origin_read_routes(self):
        requested_paths = re.findall(r"getJson\([\"']([^\"']+)[\"']\)", self.script)
        self.assertCountEqual(requested_paths, ["/health", "/v1/runtimes",
                                                "/v1/system", "/v1/resources"])
        self.assertNotRegex(self.script, r"https?://")
        self.assertNotRegex(self.script, r"/v1/inference|method\s*:\s*[\"']POST")

    def test_gui_normalizes_runtime_status_and_model_aliases(self):
        self.assertIn("function normalizeRuntimeCatalog", self.script)
        for expected in ("authorized_models", "allowed_models", "available",
                         "unavailable", "configured", "unknown"):
            with self.subTest(expected=expected):
                self.assertIn(expected, self.script)

    def test_gui_renders_api_values_as_text(self):
        self.assertIn("textContent", self.script)
        self.assertNotIn("innerHTML", self.script)

    def test_gui_does_not_render_raw_backend_errors(self):
        self.assertIn("Não foi possível consultar", self.script)
        self.assertNotIn("error.message", self.script)
        self.assertNotIn("runtime.error", self.script)

    def test_gui_views_support_direct_hash_navigation(self):
        self.assertIn('href="#overview"', self.html)
        self.assertIn('href="#models"', self.html)
        self.assertIn('id="overview"', self.html)
        self.assertIn('id="models"', self.html)


if __name__ == "__main__":
    unittest.main()
