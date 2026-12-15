import subprocess
import unittest
from pathlib import Path
from tests.test_gui_normalization_runtime import NODE

APP = Path(__file__).parents[1] / 'src/openhybridai/gui/app.js'
HARNESS = r'''
const fs = require('node:fs'), vm = require('node:vm'), assert = require('node:assert/strict');
class Node {
  constructor() { this.children=[]; this.value=''; this.hidden=false; this.disabled=false; this.attrs={}; this.textContent=''; }
  append(...nodes) { this.children.push(...nodes); }
  replaceChildren(...nodes) { this.children=nodes; this.value=''; }
  get options() { return this.children; }
  setAttribute(k,v) { this.attrs[k]=v; }
  removeAttribute(k) { delete this.attrs[k]; }
  addEventListener() {}
  querySelector(id) { return get(id.slice(1)); }
}
const nodes=new Map(), get=id=>{ if(!nodes.has(id)) nodes.set(id,new Node()); return nodes.get(id); };
get('chat-picker').hidden=true;
const links=['overview','chat','models','execution','hardware','diagnostics'].map(id=>Object.assign(new Node(),{hash:'#'+id}));
let calls=[], confirmations=0, consent=false;
const ctx={document:{getElementById:get,createElement:()=>new Node(),querySelectorAll:()=>links},
 window:{location:{hash:''},localStorage:{getItem:()=>null,setItem(){}},confirm:()=>{ confirmations++; return consent; }},
 fetch:async(url,options)=>{calls.push({url,options}); return {ok:true,json:async()=>({response:'ok'})};}, console};
vm.createContext(ctx);
const source=fs.readFileSync(process.argv[1],'utf8');
vm.runInContext(source.slice(0,source.indexOf('\ndocument.getElementById("refresh").addEventListener')),ctx);
const run=s=>vm.runInContext(s,ctx);
const status={nvidia_ultra:{configured:true},bolt:{authorized:true}};
const payload={runtimes:{amd:{state:'available',authorized_models:['qwen3:4b-instruct-2507-q4_K_M']}}};
ctx.status=status; ctx.payload=payload;
(async()=>{
CASE
})().catch(e=>{console.error(e);process.exit(1)});
'''


@unittest.skipUnless(NODE, 'Node.js required for GUI behavior')
class OnboardingTests(unittest.TestCase):
    def check_js(self, case):
        result = subprocess.run([NODE, '-e', HARNESS.replace('CASE', case), str(APP)], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_default_chat_preserves_explicit_navigation(self):
        self.check_js("""
run('selectView()'); assert.equal(get('chat').hidden,false); assert.equal(get('overview').hidden,true);
ctx.window.location.hash='#overview'; run('selectView()'); assert.equal(get('overview').hidden,false);
ctx.window.location.hash='#models'; run('selectView()'); assert.equal(get('models').hidden,false);
ctx.window.location.hash='#unknown'; run('selectView()'); assert.equal(get('chat').hidden,false);
""")

    def test_no_submission_before_destination_choice(self):
        self.check_js("""
run('updateChatOptions(status,payload)'); assert.equal(get('chat-send').disabled,false);
assert.equal(get('first-setup').hidden,true);
get('chat-prompt').value='hello'; await run('submitChat({preventDefault(){}})'); assert.equal(calls.length,0);
assert.equal(get('chat-picker').hidden,false);
run('chooseChatMode("local"); cancelPicker()');
assert.equal(get('chat-prompt').value,'hello');
assert.equal(get('chat-picker').hidden,true);
assert.equal(calls.length,0);
""")

    def test_local_choice_never_contains_online_and_refresh_does_not_switch(self):
        self.check_js("""
get('chat-prompt').value='rascunho';
run('updateChatOptions(status,payload); chooseChatMode("local")');
assert.equal(get('chat-prompt').value,'rascunho'); assert.equal(calls.length,0);
assert.equal(get('chat-model').options.some(o=>o.value==='ultra'),false);
assert.equal(get('chat-send').disabled,false);
run('updateChatOptions(status,{runtimes:{}})');
assert.equal(get('chat-send').disabled,true); assert.equal(get('chat-setup').attrs.href,'#models');
assert.equal(get('chat-mode-local').attrs['aria-pressed'],'true');
""")

    def test_online_cancel_and_confirm(self):
        self.check_js("""
run('updateChatOptions(status,payload); chooseChatMode("online")');
assert.equal(get('chat-model').value,'ultra'); get('chat-prompt').value='hello';
await run('submitChat({preventDefault(){}})'); assert.equal(calls.length,0); assert.equal(confirmations,1);
consent=true; await run('submitChat({preventDefault(){}})'); assert.equal(calls.length,1);
assert.equal(calls[0].url,'/v1/nvidia/chat'); assert.equal(JSON.parse(calls[0].options.body).confirmed,true);
""")

    def test_unconfigured_online_stays_online_and_guides_setup(self):
        self.check_js("""
run('updateChatOptions({nvidia_ultra:{configured:false}},payload); chooseChatMode("online")');
assert.equal(get('chat-send').disabled,true); assert.equal(get('chat-setup').attrs.href,'#integrations');
assert.equal(get('chat-mode-online').attrs['aria-pressed'],'true');
get('chat-model').value='ultra'; get('chat-prompt').value='hello';
await run('submitChat({preventDefault(){}})'); assert.equal(calls.length,0);
""")

    def test_refresh_and_double_submit_while_request_pending(self):
        self.check_js("""
run('updateChatOptions(status,payload); chooseChatMode("local")');
get('chat-prompt').value='hello'; let resolveRequest;
ctx.fetch=(url,options)=>{ calls.push({url,options}); return new Promise(resolve=>{resolveRequest=resolve;}); };
const pending=run('submitChat({preventDefault(){}})');
run('updateChatOptions(status,payload); chooseChatMode("online")');
assert.equal(get('chat-send').disabled,true); assert.equal(get('chat-mode-local').attrs['aria-pressed'],'true');
await run('submitChat({preventDefault(){}})'); assert.equal(calls.length,1);
assert.equal(calls[0].url,'/v1/inference'); assert.equal(JSON.parse(calls[0].options.body).provider,'local');
resolveRequest({ok:true,json:async()=>({response:'done'})}); await pending;
assert.equal(get('chat-send').disabled,false);
""")

    def test_failed_online_request_never_falls_back_to_local(self):
        self.check_js("""
run('updateChatOptions(status,payload); chooseChatMode("online")');
get('chat-prompt').value='hello'; consent=true;
ctx.fetch=async(url,options)=>{calls.push({url,options}); return {ok:false,json:async()=>({error:'private'})};};
await run('submitChat({preventDefault(){}})'); assert.equal(calls.length,1);
assert.equal(calls[0].url,'/v1/nvidia/chat'); assert.equal(get('chat-error').hidden,false);
assert.equal(get('chat-prompt').value,'hello'); assert.equal(get('chat-mode-online').attrs['aria-pressed'],'true');
""")


    def test_skip_setup_survives_refresh_without_sending(self):
        self.check_js("""
get('chat-prompt').value='rascunho';
run('updateChatOptions({}, {runtimes:{}})');
assert.equal(get('first-setup').hidden,false);
run('skipSetup(); updateChatOptions({}, {runtimes:{}})');
assert.equal(get('first-setup').hidden,true);
assert.equal(get('chat-prompt').value,'rascunho');
assert.equal(calls.length,0);
await run('submitChat({preventDefault(){}})');
assert.equal(get('chat-picker').hidden,false);
assert.equal(calls.length,0);
""")

    def test_compose_then_select_and_confirm_local(self):
        self.check_js("""
run('updateChatOptions({},payload)');
assert.equal(get('first-setup').hidden,true);
get('chat-prompt').value='teste local';
await run('submitChat({preventDefault(){}})');
run('chooseChatMode("local")');
assert.equal(calls.length,0);
assert.equal(get('chat-send').textContent,'Confirmar envio');
await run('submitChat({preventDefault(){}})');
assert.equal(calls.length,1);
assert.equal(calls[0].url,'/v1/inference');
assert.equal(JSON.parse(calls[0].options.body).prompt,'teste local');
""")
