"""Exercise the same controls embedded in Studio, standalone reports, and the demo."""
from pathlib import Path
import shutil
import subprocess
import unittest

STATIC = Path(__file__).resolve().parents[1] / "matfm_live" / "static"


def check_js(source):
    subprocess.run(["node", "-"], input="const assert=require('node:assert/strict');\n"+source,
                   text=True, check=True)


@unittest.skipUnless(shutil.which("node"), "Node.js is optional")
class StudioUI(unittest.TestCase):
    def test_public_link_normalization_and_local_history(self):
        diagnostics = (STATIC / "diagnostics.js").read_text(encoding="utf8")
        launcher = (STATIC / "launcher.js").read_text(encoding="utf8")
        check_js(diagnostics + launcher[launcher.index("function recentCheckpoints()"):] + r"""
const root='https://huggingface.co/lab/model', file=root+'/resolve/main/sub/weight.safetensors';
assert.deepEqual(parseCheckpointLink(root+'/tree/main/'),{repo:true,url:root});
assert.deepEqual(parseCheckpointLink(file.replace('/resolve/','/blob/')+'?download=true'),
                 {url:file,family:'chgnet_probe'});
assert.equal(parseCheckpointLink('https://raw.githubusercontent.com/lab/models/main/a.json').family,'composition');
assert.equal(parseCheckpointLink('https://github.com/lab/models/releases/download/v1/a.json').family,'composition');
for(const link of ['https://huggingface.co/facebook/UMA', 'facebook/UMA',
                   'https://huggingface.co/facebook/UMA/resolve/main/uma-s-1p1.pt',
                   root+'/blob/main/uma-s-1p1.pt'])assert.equal(parseCheckpointLink(link).issue,'uma');
for(const link of [file+'?token=private',file+'#secret','hf_123456abcdef','https://user:pw@huggingface.co/lab/model'])
  assert.equal(parseCheckpointLink(link).issue,'credentials');
for(const link of ['https://127.0.0.1/a.json','http://huggingface.co/lab/model',root+'/tree/other',
                   file.replace('sub','..'),file+'.pt',root+'/resolve/main/../../file.json'])
  assert.ok(parseCheckpointLink(link).issue);
const extra={},store=new Map();
let localStorage={getItem:k=>store.get(k),setItem:(k,v)=>store.set(k,v),removeItem:k=>store.delete(k)};
const links=recentCheckpoints(),id='9'.repeat(64);
for(let i=0;i<=6;i++)links.remember(root+i,id);
links.remember(root+'4',id);
links.remember(root+'?token=secret',id);
assert.deepEqual(recentCheckpoints().entries.map(x=>x.url),[4,6,5,3,2].map(i=>root+i));
assert.equal(recentCheckpoints().entries[0].id,id);
assert.ok(![...store.values()].join('').includes('secret'));
links.remove(root+'6');
assert.equal(recentCheckpoints().entries.length,4);
extra.demo=true;
assert.equal(recentCheckpoints().entries.length,0);
extra.demo=false;
for(const row of links.entries)links.remove(row.url);
assert.equal(store.size,0);
localStorage=null;
const ephemeral=recentCheckpoints();
ephemeral.remember(root);
assert.equal(ephemeral.entries[0].url,root);
""")

    def test_switch_remembers_choice_without_requiring_storage(self):
        viewer = (STATIC / "viewer.js").read_text(encoding="utf8")
        index = (STATIC / "index.html").read_text(encoding="utf8")
        self.assertIn('id="themeSwitch" role="switch"', index)
        init = index.split("<script>", 1)[1].split("</script>", 1)[0]
        check_js(r"""
let saved='on',stageJob,localStorage={getItem:()=>saved,setItem:(k,v)=>saved=v};
const els={themeSwitch:{setAttribute(k,v){this[k]=v}}, darkPalette:{media:'not all'}};
const $=id=>els[id],document={getElementById:$};
""" + init + viewer[viewer.index("const nightMode="):viewer.index("function setupPlot")] + r"""
assert.equal($('themeSwitch')['aria-checked'],'true');
assert.equal($('darkPalette').media,'screen');
$('themeSwitch').onclick();
assert.equal($('themeSwitch')['aria-checked'],'false');
assert.equal(saved,'off');
localStorage=null;
$('themeSwitch').onclick();
assert.equal($('darkPalette').media,'screen');
""")
