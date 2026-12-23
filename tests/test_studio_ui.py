"""Exercise the same controls embedded in Studio, standalone reports, and the demo."""
from pathlib import Path
import shutil
import subprocess
import unittest

STATIC = Path(__file__).resolve().parents[1] / "matfm_live" / "static"


def check_js(source):
    subprocess.run(["node", "-"], input=(STATIC / "locale.js").read_text(encoding="utf8") + "const assert=require('node:assert/strict');\n"+source,
                   text=True, check=True, cwd=STATIC.parents[1])


@unittest.skipUnless(shutil.which("node"), "Node.js is optional")
class StudioUI(unittest.TestCase):
    def test_language_preference_and_static_controls(self):
        check_js(r"""
const label={nodeType:3,data:'평가 결과 '},icon={nodeType:1};
const nav={childNodes:[icon,label],dataset:{en:'Results',enLabel:'Results tab'},
  hasAttribute:k=>k==='data-en',getAttribute:k=>'결과 탭',setAttribute(k,v){this[k]=v}};
bindLanguage({querySelectorAll:()=>[nav]});
assert.equal(label.data,'평가 결과 ');
setLanguage('en');
assert.equal(label.data,'Results ');
assert.equal(nav['aria-label'],'Results tab');
assert.equal(nav.childNodes[0],icon);
assert.equal(serverMessage('연구실 모델'), '연구실 모델');
assert.equal(serverMessage('기록 검증 실패, WBM ID 불일치'), 'Log verification failed. WBM ID mismatch');
setLanguage('ko');
assert.equal(label.data,'평가 결과 ');
assert.equal(nav['aria-label'],'결과 탭');
""")
        locale = (STATIC / "locale.js").read_text(encoding="utf8")
        for getter, expected in (("return 'en'", "en"), ("return 'invalid'", "ko"),
                                 ("throw Error('denied')", "ko")):
            script = ("globalThis.localStorage={getItem(){" + getter + "}};\n" + locale +
                      f"\nrequire('node:assert/strict').equal(language,'{expected}')")
            subprocess.run(["node", "-"], input=script, text=True, check=True, timeout=10)

    def test_benchmark_settings_belong_to_the_selected_suite(self):
        launcher = (STATIC / "launcher.js").read_text(encoding="utf8")
        check_js("const setInterval=()=>{};\n" + launcher + r"""
const studio=true,extra={},esc=String,number=String,physical=String;
const parseCheckpointLink=()=>({}),nodes={};
const $=id=>nodes[id]??={value:'',checked:false,options:[],classList:{toggle(){}},querySelectorAll:()=>[]};
const config={tasks:['matbench_steels'],models:[
  {id:'both',label:'Both',suites:['discovery','matbench']},
  {id:'baseline',label:'ExtraTrees',suites:['matbench']}
]};
const task={value:config.tasks[0],nextElementSibling:{}};
$('taskSet').querySelectorAll=selector=>selector.includes(':checked')&&!task.checked?[]:[task];
const mbTarget=()=>null;
historySetup=dropSetup=linkSetup=()=>{};
drawStudio();
function check(suite,discovery,mb){
  fields();
  assert.equal(getPlan().data.suite,suite);
  assert.equal($('pickCrystal').hidden,!discovery);
  assert.equal($('pickTasks').hidden,!mb);
  assert.equal($('launch').disabled,!suite);
  assert.deepEqual(getPlan().data.tasks,mb?[task.value]:[]);
}
check('',false,false);
assert.equal($('planList').innerHTML,'');
assert.match($('formHint').textContent,/실행하려면.*평가 범위/);
assert.equal($('benchWBM').textContent,'5개 과제 지원');
$('enableWBM').checked=true;
check('discovery',true,false);
assert.equal($('formHint').textContent,'');
assert.equal(getPlan().data.discovery_tasks,'wbm');
assert.equal(getPlan().data.wbm_scope,'preview');
assert.equal(getPlan().data.limit,96);
assert.equal(getPlan().data.steps,80);
$('wbmScope').value='full';
$('wbmScope').onchange();
assert.equal(getPlan().data.limit,256963);
$('enableMB').checked=$('discoveryAll').checked=$('timeMD').checked=true;
$('nMD').value=60;
$('dtMD').value=1;
check('auto',true,true);
assert.equal(getPlan().data.discovery_tasks,'all');
assert.equal($('benchWBM').textContent,'5개 과제 지원');
assert.equal(getPlan().data.md_steps,60);
const before=JSON.stringify(getPlan().data);
setLanguage('en');
assert.equal($('benchWBM').textContent,'5 tasks supported');
assert.equal($('launch').textContent,'Evaluate all 256,963 materials →');
assert.match($('planList').innerHTML,/Measure MD speed/);
assert.equal(JSON.stringify(getPlan().data),before);
setLanguage('ko');
assert.equal(JSON.stringify(getPlan().data),before);
$('enableWBM').checked=false;
check('matbench',false,true);
assert.equal(getPlan().data.discovery_tasks,'wbm');
assert.equal(getPlan().data.md_steps,0);
assert.equal($('mdValues').hidden,true);
$('enableMB').checked=false;
check('',false,false);
$('enableWBM').checked=true;
$('model').value='baseline';
suiteOptions();
check('',false,false);
assert.ok($('enableWBM').disabled);
assert.equal($('benchWBM').textContent,'지원하지 않음');
""")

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

    def test_offline_examples_match_registered_checkpoint_directories(self):
        launcher = (STATIC / "launcher.js").read_text(encoding="utf8")
        check_js(launcher[launcher.index("function configureOffline()"):launcher.index("setInterval(")] + r"""
const labels={steels:'',WBM:''}, $=()=>({}), drawStudio=()=>{};
let config;
configureOffline();
const registry=require('./models.json').models;
const offline=config.models.filter(m=>m.requires_checkpoint);
assert.ok(offline.length>=2);
for(const m of offline){
  const server=registry.find(model=>model.id===m.id);
  assert.ok(server.checkpoint_dir);
  assert.equal(m.checkpoint_dir,server.checkpoint_dir);
  assert.equal(m.module,server.module);
}
""")

    def test_return_from_new_detail_keeps_filtered_list(self):
        js = (STATIC / "dashboard.js").read_text(encoding="utf8")
        check_js(js[js.index("function showView("):js.index("function render()")] + r"""
const trail=[],studio=true,stopPlay=()=>{},render=()=>{},window={scrollTo(){}};
let view='overview',active={},detailFrom;
const returnPoint=()=>({view,y:0});
showView('detail');
showView('explorer');
showView('detail');
assert.equal(detailFrom,'explorer');
goBack();
assert.equal(view,'explorer');
goBack();
assert.equal(view,'overview');
assert.equal(trail.length,0);
""")

    def test_progress_counts_finished_units_and_separates_warmup(self):
        js = (STATIC / "dashboard.js").read_text(encoding="utf8")
        check_js(js[js.index("function progressMeter("):js.index("function liveBlock(")] + r"""
const fetching=true,extra={},now=()=>32,number=String,esc=String;
const run={task:{total:3},raw:[{type:'frame',step:80}]};
const items=()=>[run],reportOf=()=>({status:'running'}),isDiscovery=()=>true;
const wbmTally=()=>({done:1}),phaseCaption=()=>'',taskName=()=>'',eta=()=>null,duration=now;
const stage=liveStage();
assert.equal(stage.done,1);
assert.equal(stage.total,3);
assert.match(progressMeter(stage.done,stage.total,stage.unit),/33.3%/);
assert.doesNotMatch(progressMeter(10,null,'개'),/value=|%/);
assert.doesNotMatch(progressMeter(256962,256963,'개'),/100%/);
extra.measuring={atoms:10,warmup_done:4,warmup_total:10,steps:60,step:0};
assert.equal(liveStage().done,4);
assert.equal(liveStage().total,10);
assert.match(liveStage().caption,/제외/);
""")
