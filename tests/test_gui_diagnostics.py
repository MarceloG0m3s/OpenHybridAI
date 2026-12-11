import json
import shutil
import subprocess
import unittest
from pathlib import Path

APP_JS = Path(__file__).parents[1] / 'src/openhybridai/gui/app.js'
NODE = shutil.which('node')
HARNESS = r'''
const fs = require('node:fs');
const vm = require('node:vm');
const source = fs.readFileSync(process.argv[1], 'utf8');
const payload = JSON.parse(fs.readFileSync(0, 'utf8'));
class Node {
  constructor() { this.children = []; this.textContent = ''; }
  append(...items) { this.children.push(...items); }
  replaceChildren(...items) { this.children = items; }
  flatten() { return this.textContent + this.children.map(n => n.flatten()).join(' '); }
}
const list = new Node();
list.textContent = '';
const old = new Node(); old.textContent = 'OLD SNAPSHOT'; list.append(old);
const requests = [];
const context = {
  document: { getElementById: () => ({addEventListener() {}}), createElement: () => new Node(),
    querySelector: () => list },
  window: {setTimeout, clearTimeout}, AbortController,
  fetch: async (path, options) => {
    requests.push({path, method: options.method});
    if (payload.fail === path) throw new Error('PRIVATE ERROR');
    return {ok: path !== '/v1/storage', status: path === '/v1/storage' ? 503 : 200,
      json: async () => ({ready: false, status: 'ok', enabled: false, runtimes: {}})};
  },
};
vm.createContext(context);
vm.runInContext(source.slice(0, source.indexOf('\ndocument.getElementById("refresh").addEventListener')),
                context);
context.refreshDiagnostics().then(() => process.stdout.write(JSON.stringify({
  text: list.flatten(), cards: list.children.length, requests,
})));
'''

@unittest.skipUnless(NODE, 'Node.js required')
class DiagnosticsFetchTests(unittest.TestCase):
    def run_view(self, fail=None):
        result = subprocess.run([NODE, '-e', HARNESS, str(APP_JS)],
                                input=json.dumps({'fail': fail}), text=True,
                                capture_output=True, check=True, timeout=15)
        return json.loads(result.stdout)

    def test_failed_section_does_not_hide_other_sections_or_retain_old_data(self):
        result = self.run_view('/health')
        self.assertEqual(result['cards'], 4)
        self.assertIn('Consulta indisponível', result['text'])
        self.assertIn('Armazenamento indisponível', result['text'])
        self.assertNotIn('PRIVATE ERROR', result['text'])
        self.assertNotIn('OLD SNAPSHOT', result['text'])
        self.assertEqual(result['text'].count('Consulta:'), 4)

    def test_only_expected_read_only_routes_are_requested(self):
        result = self.run_view()
        self.assertEqual({r['path'] for r in result['requests']},
                         {'/health', '/v1/storage', '/v1/runtimes', '/v1/desktop-guard'})
        self.assertTrue(all(r['method'] == 'GET' for r in result['requests']))
        self.assertIn('API respondendo', result['text'])
        self.assertIn('permissões', result['text'])

if __name__ == '__main__':
    unittest.main()
