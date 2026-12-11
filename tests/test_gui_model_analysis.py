import json
import shutil
import subprocess
import unittest
from pathlib import Path

NODE = shutil.which('node')
APP = Path(__file__).parents[1] / 'src/openhybridai/gui/app.js'
HARNESS = r'''
const fs = require('node:fs'), vm = require('node:vm');
const input = JSON.parse(fs.readFileSync(0, 'utf8'));
class Node {
  constructor() { this.children = []; this.textContent = ''; this.hidden = false; this.disabled = false; }
  append(...items) { this.children.push(...items); }
  replaceChildren(...items) { this.children = items; }
  addEventListener() {}
  flatten() { return this.textContent + this.children.map(n => n.flatten()).join(' '); }
}
const nodes = new Map();
const node = key => { if (!nodes.has(key)) nodes.set(key, new Node()); return nodes.get(key); };
const calls = [];
let release;
const payload = {analysis_performed: true, analyzed_at: '2026-12-11T00:00:00Z', models: [
  {alias: 'model:tag', name: 'Model', runtimes: [{runtime: 'default', state: 'available', analysis: {
    cpu: {capacity: 'estimated_fit', current: 'insufficient_memory'}, gpu: {capacity: 'unknown', current: 'unknown'}}}]}]};
const context = {document: {getElementById: node, querySelector: s => node(s.slice(1)), createElement: () => new Node()},
  window: {confirm: () => input.consent, setTimeout, clearTimeout}, AbortController,
  fetch: async (url, options) => {calls.push({url, options}); if (input.late) await new Promise(r => release = r);
    return {ok: true, json: async () => payload}; }};
vm.createContext(context);
const source = fs.readFileSync(process.argv[1], 'utf8');
vm.runInContext(source.slice(0, source.indexOf('\ndocument.getElementById("refresh").addEventListener')), context);
(async () => {
  const request = context.analyzeModelCatalog();
  if (input.late) {context.clearModelAnalysis(); release();}
  await request;
  if (input.clear) context.clearModelAnalysis();
  process.stdout.write(JSON.stringify({calls, text: node('model-catalog-list').flatten(),
    status: node('model-analysis-status').textContent, disabled: node('model-analyze').disabled}));
})();
'''

@unittest.skipUnless(NODE, 'Node.js required')
class ModelAnalysisGUI(unittest.TestCase):
    def run_case(self, **payload):
        result = subprocess.run([NODE, '-e', HARNESS, str(APP)], input=json.dumps(payload),
                                capture_output=True, text=True, check=True, timeout=20)
        return json.loads(result.stdout)

    def test_denial_sends_no_request(self):
        self.assertEqual(self.run_case(consent=False)['calls'], [])

    def test_consent_sends_only_analysis_and_renders_both_modes(self):
        result = self.run_case(consent=True)
        self.assertEqual(len(result['calls']), 1)
        self.assertEqual(result['calls'][0]['url'], '/v1/models/analyze')
        self.assertEqual(json.loads(result['calls'][0]['options']['body']), {'confirmed': True})
        self.assertIn('CPU/RAM', result['text'])
        self.assertIn('GPU', result['text'])
        self.assertIn('Sem medição', result['text'])
        self.assertIn('memória insuficiente', result['text'])
        self.assertFalse(result['disabled'])

    def test_clear_removes_analysis_without_persistent_permission(self):
        result = self.run_case(consent=True, clear=True)
        self.assertNotIn('Capacidade:', result['text'])
        self.assertIn('não realizada', result['status'])

    def test_late_response_does_not_restore_cleared_results(self):
        result = self.run_case(consent=True, late=True)
        self.assertNotIn('Capacidade:', result['text'])
        self.assertFalse(result['disabled'])

if __name__ == '__main__':
    unittest.main()
