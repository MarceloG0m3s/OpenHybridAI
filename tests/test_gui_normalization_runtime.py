import json
import shutil
import subprocess
import unittest
from pathlib import Path


APP_JS = Path(__file__).parents[1] / "src" / "openhybridai" / "gui" / "app.js"
NODE = shutil.which("node")
if NODE:
    try:
        NODE_PROBE = subprocess.run(
            [NODE, "--version"], stdin=subprocess.DEVNULL,
            capture_output=True, text=True, timeout=3,
        )
    except (OSError, subprocess.TimeoutExpired):
        NODE = None
    else:
        if NODE_PROBE.returncode != 0:
            NODE = None
NODE_HARNESS = r'''
const fs = require("node:fs");
const vm = require("node:vm");
const source = fs.readFileSync(process.argv[1], "utf8");
const bootstrap = source.slice(0, source.indexOf('\ndocument.getElementById("refresh").addEventListener'));
const context = { document: { getElementById: () => ({ addEventListener() {} }) } };
vm.createContext(context);
vm.runInContext(bootstrap + "\nglobalThis.normalizeRuntimeCatalog = normalizeRuntimeCatalog;", context);
const payload = JSON.parse(fs.readFileSync(0, "utf8"));
process.stdout.write(JSON.stringify(context.normalizeRuntimeCatalog(payload)));
'''


@unittest.skipUnless(NODE, "Node.js is required for GUI message behavior")
class InferenceErrorMessageTests(unittest.TestCase):
    def message(self, payload):
        harness = NODE_HARNESS.replace("normalizeRuntimeCatalog", "inferenceErrorMessage")
        result = subprocess.run([NODE, "-e", harness, str(APP_JS)],
                                input=json.dumps(payload), text=True,
                                capture_output=True, check=True)
        return json.loads(result.stdout)

    def test_memory_reasons_have_specific_actionable_messages(self):
        for reason, expected in (("ram_low", "RAM"),
                                 ("target_vram_low", "VRAM"),
                                 ("swap_occupancy_high", "swap")):
            with self.subTest(reason=reason):
                message = self.message({"reasons": [reason]})
                self.assertIn(expected, message)
                self.assertIn("tente novamente", message)

    def test_unknown_or_malformed_errors_do_not_expose_backend_details(self):
        fallback = self.message(None)
        for payload in ({"reasons": "ram_low"}, {"reasons": ["unknown"]},
                        {"error": "private backend details"}, {}, []):
            self.assertEqual(self.message(payload), fallback)


@unittest.skipUnless(NODE, "Node.js is optional; browser normalization cases require it")
class RuntimeCatalogBehaviorTests(unittest.TestCase):
    def normalize(self, payload):
        result = subprocess.run(
            [NODE, "-e", NODE_HARNESS, str(APP_JS)],
            input=json.dumps(payload),
            text=True,
            capture_output=True,
            check=True,
        )
        return json.loads(result.stdout)

    def test_unavailable_ollama_does_not_expose_aliases(self):
        self.assertEqual(self.normalize({"runtimes": {
            "ollama": {"state": "unavailable", "authorized_models": ["hidden:1"]}
        }}), [{"name": "ollama", "kind": "ollama", "state": "unavailable", "models": []}])

    def test_missing_null_and_malformed_ollama_aliases_are_unknown(self):
        for runtime in (
            {"state": "available"},
            {"state": "available", "authorized_models": None},
            {"state": "available", "authorized_models": ["valid:1", 7]},
        ):
            with self.subTest(runtime=runtime):
                row = self.normalize({"runtimes": {"ollama": runtime}})[0]
                self.assertEqual((row["state"], row["models"]), ("unknown", []))

    def test_malformed_managed_aliases_are_unknown(self):
        row = self.normalize({"runtimes": {}, "managed_runtimes": {
            "managed": {"state": "configured", "allowed_models": [None]}
        }})[0]
        self.assertEqual((row["state"], row["models"]), ("unknown", []))

    def test_malformed_top_level_catalog_is_unknown(self):
        for payload in ({}, {"runtimes": None}, None):
            with self.subTest(payload=payload):
                row = self.normalize(payload)[0]
                self.assertEqual((row["state"], row["models"]), ("unknown", []))


@unittest.skipUnless(NODE, "Node.js is required for diagnostics behavior")
class DiagnosticBehaviorTests(unittest.TestCase):
    def lines(self, kind, data):
        harness = NODE_HARNESS.replace("normalizeRuntimeCatalog", "diagnosticLines").replace(
            "context.diagnosticLines(payload)", "context.diagnosticLines(payload.kind, payload.data)")
        result = subprocess.run([NODE, "-e", harness, str(APP_JS)],
                                input=json.dumps({"kind": kind, "data": data}),
                                text=True, capture_output=True, check=True)
        return " ".join(json.loads(result.stdout))

    def test_storage_failure_is_actionable_and_omits_private_details(self):
        text = self.lines("storage", {"ready": False, "error": "SECRET", "path": "/private"})
        self.assertIn("permissões", text)
        self.assertIn("Desconhecido", text)
        self.assertNotIn("SECRET", text)
        self.assertNotIn("/private", text)

    def test_disabled_monitor_does_not_claim_disabled_guard(self):
        text = self.lines("guard", {"enabled": False})
        self.assertIn("por solicitação", text)
        self.assertNotIn("proteção desabilitada", text)

    def test_stale_guard_reports_memory_pressure_without_raw_reasons(self):
        text = self.lines("guard", {"enabled": True, "stale": True, "runtimes": {
            "amd": {"last_pressure_reasons": ["ram_low", "SECRET"]}}})
        self.assertIn("antiga", text)
        self.assertIn("RAM", text)
        self.assertNotIn("SECRET", text)

    def test_unavailable_runtime_gives_service_guidance(self):
        text = self.lines("runtimes", {"runtimes": {"amd": {"state": "unavailable", "error": "SECRET"}}})
        self.assertIn("serviço local", text)
        self.assertNotIn("SECRET", text)

    def test_malformed_diagnostics_are_unknown(self):
        for kind in ("health", "storage", "guard", "runtimes"):
            self.assertIn("desconhecido", self.lines(kind, None))


if __name__ == "__main__":
    unittest.main()
