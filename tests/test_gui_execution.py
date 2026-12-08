import json
import shutil
import subprocess
import unittest
from pathlib import Path


APP_JS = Path(__file__).parents[1] / "src" / "openhybridai" / "gui" / "app.js"
NODE = shutil.which("node")
NODE_HARNESS = r'''
const fs = require("node:fs");
const vm = require("node:vm");
const source = fs.readFileSync(process.argv[1], "utf8");
const bootstrap = source.slice(0, source.indexOf('\ndocument.getElementById("refresh").addEventListener'));
class Node {
  constructor() { this.children = []; this.dataset = {}; this.textContent = ""; }
  append(...items) { this.children.push(...items); }
  replaceChildren(...items) { this.children = items; }
  setAttribute() {}
  flatten() { return this.textContent + this.children.map((child) => child.flatten()).join(" "); }
}
const context = { document: { getElementById: () => ({ addEventListener() {} }), createElement: () => new Node() } };
vm.createContext(context);
vm.runInContext(bootstrap + "\nglobalThis.normalizeExecutionStatus = normalizeExecutionStatus; globalThis.renderExecutionStatus = renderExecutionStatus; globalThis.fetchExecutionStatus = fetchExecutionStatus;", context);
const payload = JSON.parse(fs.readFileSync(0, "utf8"));
if (payload.action === "fetch") {
  const requests = [];
  context.fetch = async (path, options) => {
    requests.push({path, method: options.method});
    if (payload.fail.includes(path)) return {ok: false, json: async () => ({})};
    return {ok: true, json: async () => payload.responses[path]};
  };
  context.fetchExecutionStatus().then((data) => process.stdout.write(JSON.stringify({data, requests})));
} else {
const data = context.normalizeExecutionStatus(payload.scheduler, payload.runtimes);
data.checkedAt = new Date();
const root = { nodes: new Map(), querySelector(selector) {
  if (!this.nodes.has(selector)) this.nodes.set(selector, new Node());
  return this.nodes.get(selector);
} };
context.renderExecutionStatus(data, root);
process.stdout.write(JSON.stringify({data, rendered: [...root.nodes.values()].map((node) => node.flatten()).join(" ")}));
}
'''


@unittest.skipUnless(NODE, "Node.js is optional; browser normalization cases require it")
class ExecutionNormalizationTests(unittest.TestCase):
    def run_harness(self, payload):
        result = subprocess.run(
            [NODE, "-e", NODE_HARNESS, str(APP_JS)],
            input=json.dumps(payload),
            text=True, capture_output=True, check=True,
        )
        return json.loads(result.stdout)

    def normalize(self, scheduler, runtimes):
        return self.run_harness({"scheduler": scheduler, "runtimes": runtimes})

    def test_valid_snapshot_normalizes_queue_and_runtime_states(self):
        result = self.normalize(
            {"active": 1, "pending": 2, "max_active": 1, "max_pending": 4,
             "wait_seconds": 30, "execution_state_uncertain": True,
             "active_runtimes": ["llama-amd"], "resident_runtimes": ["llama-nvidia"]},
            {"runtimes": {"ollama": {"state": "available", "authorized_models": ["qwen:4b"]}},
             "managed_runtimes": {"managed": {"state": "configured", "allowed_models": ["model"]}}},
        )
        result = result["data"]
        self.assertEqual(result["scheduler"], {
            "state": "available", "active": 1, "pending": 2, "maxActive": 1,
            "maxPending": 4, "waitSeconds": 30, "uncertain": True,
            "activeRuntimes": ["llama-amd"], "residentRuntimes": ["llama-nvidia"],
        })
        self.assertEqual({row["name"]: row["state"] for row in result["runtimes"]},
                         {"managed": "configured", "ollama": "available"})

    def test_missing_or_malformed_queue_data_stays_unknown(self):
        for invalid in (None, -1, "0", 1.5):
            with self.subTest(invalid=invalid):
                snapshot = {"active": 0, "pending": 0, "max_active": 1,
                            "max_pending": 4, "wait_seconds": 30}
                snapshot["pending"] = invalid
                result = self.normalize(snapshot, {"runtimes": {}})["data"]["scheduler"]
                self.assertEqual(result["state"], "unknown")
                self.assertIsNone(result["pending"])
                self.assertEqual(result["active"], 0)
        result = self.normalize({}, {"runtimes": {}})["data"]["scheduler"]
        self.assertEqual(result["state"], "unknown")
        self.assertIsNone(result["active"])

    def test_optional_runtime_lists_are_filtered_without_reservation_data(self):
        result = self.normalize(
            {"active": 0, "pending": 0, "max_active": 1, "max_pending": 4,
             "wait_seconds": 30, "active_runtimes": ["amd", "", 4, "nvidia"],
             "resident_runtimes": None, "reservations": [{"id": "secret"}]},
            {"runtimes": {}},
        )["data"]
        self.assertEqual(result["scheduler"]["activeRuntimes"], ["amd", "nvidia"])
        self.assertEqual(result["scheduler"]["residentRuntimes"], [])
        self.assertNotIn("reservations", result["scheduler"])
        self.assertNotIn("secret", json.dumps(result))

    def test_rendering_displays_uncertainty_without_reservation_data(self):
        result = self.normalize(
            {"active": 1, "pending": 0, "max_active": 1, "max_pending": 4,
             "wait_seconds": 30, "execution_state_uncertain": True,
             "reservations": [{"id": "private-reservation"}]},
            {"runtimes": {}, "managed_runtimes": {
                "llama-amd": {"state": "configured", "allowed_models": ["model"]}}},
        )
        self.assertIn("Incerto", result["rendered"])
        self.assertIn("Configurado", result["rendered"])
        self.assertNotIn("private-reservation", result["rendered"])

    def fetch(self, failed=()):
        return self.run_harness({"action": "fetch", "fail": list(failed), "responses": {
            "/v1/scheduler": {"active": 1, "pending": 2, "max_active": 1,
                               "max_pending": 4, "wait_seconds": 30},
            "/v1/runtimes": {"runtimes": {"amd": {
                "state": "available", "authorized_models": ["model"]}}},
        }})

    def test_scheduler_failure_does_not_hide_runtime_availability(self):
        result = self.fetch(["/v1/scheduler"])["data"]
        self.assertEqual(result["scheduler"]["state"], "unknown")
        self.assertEqual(result["runtimes"][0]["state"], "available")

    def test_runtime_failure_does_not_hide_scheduler_counts(self):
        result = self.fetch(["/v1/runtimes"])["data"]
        self.assertEqual(result["scheduler"]["active"], 1)
        self.assertEqual(result["runtimes"][0]["state"], "unknown")

    def test_execution_refresh_uses_only_get_requests(self):
        requests = self.fetch()["requests"]
        self.assertEqual({request["path"] for request in requests},
                         {"/v1/scheduler", "/v1/runtimes"})
        self.assertTrue(all(request["method"] == "GET" for request in requests))


if __name__ == "__main__":
    unittest.main()
