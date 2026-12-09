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

    def test_gui_uses_only_same_origin_api_routes(self):
        requested_paths = re.findall(r"getJson\([\"']([^\"']+)[\"']\)", self.script)
        self.assertCountEqual(requested_paths, ["/health", "/v1/runtimes",
                                                "/v1/runtimes", "/v1/runtimes",
                                                "/v1/runtimes", "/v1/scheduler",
                                                "/v1/system", "/v1/resources",
                                                "/v1/chat/status", "/v1/settings/nvidia",
                                                "/v1/models/catalog", "/v1/models/catalog"])
        self.assertNotRegex(self.script, r"https?://")
        self.assertIn('"/v1/inference"', self.script)
        self.assertIn('"/v1/nvidia/chat"', self.script)
        self.assertIn('"/v1/settings/nvidia"', self.script)
        storage_calls = re.findall(r"localStorage\.(?:getItem|setItem)\(([^)]*)", self.script)
        self.assertTrue(storage_calls)
        self.assertTrue(all("chat-prompt" not in call for call in storage_calls))

    def test_remote_chat_confirms_before_sending_prompt(self):
        confirmation = self.script.index("window.confirm(")
        request = self.script.index('fetch(remote ? "/v1/nvidia/chat"')
        self.assertLess(confirmation, request)
        self.assertIn("confirmed: true", self.script)

    def test_automatic_priority_excludes_bolt_and_bolt_is_amd_only(self):
        priority = self.script.split("function chatPriority() {", 1)[1].split("\n}", 1)[0]
        self.assertIn("route.model !== BOLT_MODEL", priority)
        self.assertIn("runtime !== \"amd\"", self.script)
        self.assertIn("status?.bolt?.authorized !== true", self.script)

    def test_gui_never_exposes_key_or_backend_error_details(self):
        self.assertIn('type="password"', self.html)
        self.assertNotIn("error.message", self.script)
        self.assertNotIn("result.error", self.script)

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

    def test_navigation_wraps_on_narrow_screens(self):
        navigation = self.styles.split(".navigation {", 1)[1].split("}", 1)[0]
        self.assertIn("flex-wrap: wrap", navigation)

    def test_gui_views_support_direct_hash_navigation(self):
        self.assertIn('href="#overview"', self.html)
        self.assertIn('href="#models"', self.html)
        self.assertIn('id="overview"', self.html)
        self.assertIn('id="models"', self.html)

    def test_models_view_contains_curated_catalog_and_live_download_status(self):
        self.assertIn('id="model-catalog-list"', self.html)
        self.assertIn('id="model-download-status"', self.html)
        self.assertIn('aria-live="polite"', self.html)
        self.assertIn("function renderModelCatalog", self.script)

    def test_model_download_requires_confirmation_and_bounded_progress_polling(self):
        flow = self.script.split("async function startModelDownload", 1)[1].split("\n}", 1)[0]
        self.assertIn("window.confirm", flow)
        self.assertIn("confirmed: true", flow)
        self.assertIn("MAX_MODEL_DOWNLOAD_POLLS", self.script)

    def test_execution_view_is_directly_navigable(self):
        self.assertIn('href="#execution"', self.html)
        self.assertIn('id="execution"', self.html)

    def test_execution_view_has_queue_runtime_and_accessible_status_regions(self):
        self.assertIn('aria-labelledby="execution-queue-title"', self.html)
        self.assertIn('aria-labelledby="execution-runtimes-title"', self.html)
        self.assertIn('id="execution-status"', self.html)
        self.assertIn('aria-live="polite"', self.html)

    def test_execution_columns_collapse_for_narrow_screens(self):
        layout = self.styles.split(".execution-grid {", 1)[1].split("}", 1)[0]
        self.assertIn("auto-fit", layout)
        self.assertIn("min(100%", layout)


if __name__ == "__main__":
    unittest.main()
