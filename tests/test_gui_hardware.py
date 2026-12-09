import re
import unittest
from pathlib import Path


GUI_DIR = Path(__file__).parents[1] / "src" / "openhybridai" / "gui"


class HardwareGUIContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.html = (GUI_DIR / "index.html").read_text(encoding="utf-8")
        cls.script = (GUI_DIR / "app.js").read_text(encoding="utf-8")
        cls.styles = (GUI_DIR / "app.css").read_text(encoding="utf-8")

    def test_dashboard_uses_only_same_origin_api_routes(self):
        routes = re.findall(r"getJson\([\"']([^\"']+)[\"']\)", self.script)
        self.assertCountEqual(routes, ["/health", "/v1/runtimes", "/v1/runtimes",
                                      "/v1/runtimes", "/v1/runtimes", "/v1/scheduler",
                                      "/v1/system", "/v1/resources",
                                       "/v1/chat/status", "/v1/settings/nvidia",
                                       "/v1/models/catalog", "/v1/models/catalog"])
        self.assertNotRegex(self.script, r"https?://")
        for path in ("/v1/inference", "/v1/nvidia/chat", "/v1/settings/nvidia"):
            self.assertIn(f'"{path}"', self.script)

    def test_dashboard_has_direct_hardware_navigation(self):
        self.assertIn('href="#hardware"', self.html)
        self.assertIn('id="hardware"', self.html)
        self.assertIn('id="hardware-inventory"', self.html)
        self.assertIn('id="hardware-telemetry"', self.html)

    def test_dashboard_normalizes_partial_hardware_data(self):
        for token in ("normalizeHardware", "normalizeResources", "memory_total_bytes",
                      "utilization_percent", "temperature_c", "power_w", "unknown"):
            with self.subTest(token=token):
                self.assertIn(token, self.script)
        self.assertIn("replaceChildren", self.script)
        self.assertNotIn("innerHTML", self.script)
        self.assertNotIn("payload.tools", self.script)

    def test_dashboard_uses_fixed_errors_and_keeps_sections_independent(self):
        self.assertIn("Não foi possível consultar", self.script)
        self.assertIn("Promise.allSettled", self.script)
        self.assertIn("textContent", self.script)

    def test_dashboard_styles_are_local_and_responsive(self):
        self.assertNotRegex(self.styles, r"https?://|@import")
        self.assertIn("@media", self.styles)
        self.assertIn("focus-visible", self.styles)


if __name__ == "__main__":
    unittest.main()
