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
assert.equal(serverMessage('이미 종료된 평가입니다.'),'이미 끝난 평가예요.');
assert.equal(serverMessage('연구실 모델'),'연구실 모델');
setLanguage('en');
assert.equal(serverMessage('이미 종료된 평가입니다.'),'This run has already finished.');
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
const studio=true,extra={},esc=String,number=n=>n.toLocaleString('en-US'),physical=String,wbmTotal=256963;
const parseCheckpointLink=()=>({}),nodes={};
const $=id=>nodes[id]??={value:'',checked:false,options:[],classList:{toggle(){}},querySelectorAll:()=>[]};
const config={tasks:['matbench_steels'],models:[
  {id:'both',label:'Both',suites:['discovery','matbench'],devices:['cpu','cuda']},
  {id:'baseline',label:'ExtraTrees',suites:['matbench']}
]};
const task={value:config.tasks[0],nextElementSibling:{}};
$('taskSet').querySelectorAll=selector=>selector.includes(':checked')&&!task.checked?[]:[task];
const mbTarget=()=>null;
historySetup=dropSetup=linkSetup=()=>{};
drawStudio();
assert.doesNotMatch($('studio').innerHTML,/id="wbmScope"|일부 직접 지정/);
assert.match($('studio').innerHTML,/id="nWBM" min="1" max="256963"/);
assert.match($('studio').innerHTML,/id="nSteps" value="500" readonly/);
assert.match($('studio').innerHTML,/data-count="256963".*256,963 \(Full dataset\).*256,963 \(전체 데이터 사용\)/);
assert.match($('studio').innerHTML,/리포트와 결과 파일을 영구 삭제해요.*체크포인트는 그대로 남아요/);
const presets=Array.from($('studio').innerHTML.matchAll(/data-count="(\d+)"/g),
  ([,count])=>({dataset:{count},setAttribute(k,v){this[k]=v}}));
const full=presets.find(b=>+b.dataset.count===wbmTotal);
$('presets').querySelectorAll=()=>presets;
const pressed=()=>presets.filter(b=>b['aria-pressed']==='true').map(b=>+b.dataset.count);
function check(suite,discovery,mb){
  fields();
  assert.equal(getPlan().data.suite,suite);
  assert.equal($('pickCrystal').hidden,!discovery);
  assert.equal($('pickTasks').hidden,!mb);
  assert.equal($('launch').disabled,!suite);
  assert.deepEqual(getPlan().data.tasks,mb?[task.value]:[]);
}
check('',false,false);
assert.deepEqual(pressed(),[]);
assert.equal(getPlan().data.device,'cuda');
assert.equal($('device').textContent,'GPU (CUDA)');
assert.equal($('planDevice').textContent,'GPU (CUDA)');
assert.equal($('planList').innerHTML,'');
assert.match($('formHint').textContent,/실행하려면.*평가 범위/);
assert.equal($('benchWBM').textContent,'5개 과제 지원');
$('enableWBM').checked=true;
check('discovery',true,false);
assert.equal($('formHint').textContent,'');
assert.equal(getPlan().data.discovery_tasks,'wbm');
assert.equal(getPlan().data.wbm_scope,'sample');
assert.equal(getPlan().data.limit,96);
assert.equal(getPlan().data.steps,500);
assert.deepEqual(pressed(),[96]);
for(const bad of ['',0,-1,3.5,256964]){
  $('nWBM').value=bad;
  fields();
  assert.deepEqual(pressed(),[]);
  assert.equal($('launch').disabled,true);
}
$('presets').onclick({target:full});
assert.equal(getPlan().data.wbm_scope,'full');
assert.equal(getPlan().data.limit,256963);
assert.equal(getPlan().data.steps,500);
assert.deepEqual(pressed(),[wbmTotal]);
assert.equal($('launch').disabled,false);
for(const n of [1,3,96,1000,10000,256962]){
  $('nWBM').value=String(n);
  fields();
  assert.equal(getPlan().data.limit,n);
  assert.equal(getPlan().data.wbm_scope,'sample');
  assert.deepEqual(pressed(),[1,96,1000,10000].includes(n)?[n]:[]);
  assert.equal($('launch').disabled,false);
}
$('nWBM').value='256963';
fields();
assert.equal(getPlan().data.wbm_scope,'full');
assert.deepEqual(pressed(),[wbmTotal]);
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
assert.deepEqual(pressed(),[]);
assert.equal(getPlan().data.wbm_scope,'preview');
assert.equal(getPlan().data.limit,1);
assert.equal(getPlan().data.steps,1);
assert.equal(getPlan().data.discovery_tasks,'wbm');
assert.equal(getPlan().data.md_steps,0);
assert.equal($('mdValues').hidden,true);
$('enableMB').checked=false;
check('',false,false);
$('enableWBM').checked=true;
$('model').value='baseline';
suiteOptions();
check('',false,false);
assert.equal(getPlan().data.device,'cpu');
assert.equal($('device').textContent,'CPU');
assert.ok($('enableWBM').disabled);
assert.equal($('benchWBM').textContent,'지원하지 않음');
""")

    def test_single_picker_pins_revision_and_preserves_tasks(self):
        launcher = (STATIC / "launcher.js").read_text(encoding="utf8")
        check_js("const setInterval=()=>{};\n" + launcher + r"""
const studio=true,extra={},esc=String,number=String,fixed=String,wbmTotal=256963;
const parseCheckpointLink=()=>({}),nodes={},mbTarget=()=>null;
const $=id=>nodes[id]??={value:'',checked:false,classList:{toggle(){}},querySelectorAll:()=>[]};
const adapter={id:'chgnet_probe',suites:['matbench','discovery'],devices:['cuda'],
  requires_checkpoint:true,can_import:true,checkpoint_dir:'chgnet',checkpoints:[
    {id:'r2',name:'chgnet-r2scan.safetensors'},{id:'stock',name:'chgnet-0.3.0.safetensors'}]};
const config={tasks:['matbench_steels','matbench_glass'],models:[
  {id:'chgnet',suites:['discovery'],devices:['cuda']},adapter,
  {id:'mace',label:'MACE',suites:['discovery'],devices:['cuda'],preset:'mace',installed:true},
  {id:'baseline',label:'ExtraTrees',suites:['matbench'],devices:['cpu']}
]};
const tasks=config.tasks.map(value=>({value,nextElementSibling:{}}));
$('taskSet').querySelectorAll=s=>tasks.filter(t=>!s.includes(':checked')||t.checked&&!t.disabled);
historySetup=dropSetup=linkSetup=()=>{};
drawStudio();
const menu=$('model');
assert.doesNotMatch($('studio').innerHTML,/id="(?:changeModel|selectedModel|checkpoint)"|<select id="device"/);
assert.match($('studio').innerHTML,/<details class="addCheckpoint"><summary/);
assert.equal(menu.innerHTML.split('CHGNet 0.3.0').length,2);
assert.match(menu.innerHTML,/CHGNet r²SCAN/);
assert.equal(getPlan().data.checkpoint,'stock');
assert.equal(getPlan().data.device,'cuda');
$('enableWBM').checked=$('enableMB').checked=true;
tasks[0].checked=false;tasks[1].checked=true;
menu.value='chgnet_probe:r2';menu.onchange();
assert.equal(getPlan().data.checkpoint,'r2');
assert.equal(getPlan().data.model,'chgnet_probe');
assert.deepEqual(getPlan().data.tasks,['matbench_glass']);
assert.match($('weightMeta').textContent,/chgnet-r2scan.safetensors/);
assert.match($('discHint').textContent,/구조 최적화만/);
assert.equal($('planModel').textContent,'CHGNet r²SCAN');
assert.equal($('launch').disabled,false);
const selected=JSON.stringify(getPlan().data);
setLanguage('en');
assert.equal(JSON.stringify(getPlan().data),selected);
assert.match($('weightMeta').textContent,/Checkpoint/);
adapter.checkpoints[0].id='replacement';
updateStudio();
assert.equal($('launch').disabled,true);
assert.equal(getPlan().data.checkpoint,undefined);
assert.match(menu.innerHTML,/Reselect a model/);
assert.match($('formHint').textContent,/checkpoint changed/i);
assert.equal(chooseWeight('chgnet_probe','r2'),false);
adapter.checkpoints.push({id:'custom',name:'lab.safetensors'});
assert.ok(chooseWeight('chgnet_probe','custom'));
assert.equal($('launch').disabled,false);
assert.equal(getPlan().data.checkpoint,'custom');
assert.deepEqual(getPlan().data.tasks,['matbench_glass']);
assert.match(menu.innerHTML,/CHGNet \(lab\.safetensors\)/);
menu.value='mace';menu.onchange();
assert.equal($('weightMeta').hidden,true);
assert.equal(getPlan().data.suite,'discovery');
assert.ok(!('checkpoint' in getPlan().data));
assert.equal(getPlan().data.device,'cuda');
assert.equal($('enableMB').disabled,true);
menu.value='baseline';menu.onchange();
assert.equal(getPlan().data.device,'cpu');
assert.equal($('enableWBM').checked,false);
assert.equal($('launch').disabled,true);
""")

    def test_stop_is_limited_to_the_live_run(self):
        launcher = (STATIC / "launcher.js").read_text(encoding="utf8")
        check_js(launcher[launcher.index("let stoppingID="):launcher.index("function updateStudio()")] + r"""
const button={}, $=id=>{assert.equal(id,'stopRun');return button};
const studio=true, extra={}, row={id:'live',status:'running'},config={runs:[row]};
let view='overview',runID='old',confirmed=false,finish;
const window={confirm:()=>confirmed},calls=[];
const getConfig=async()=>{};
const callAPI=(path,payload)=>new Promise(resolve=>{calls.push([path,payload]);finish=resolve});
(async()=>{
  updateStopControl();
  assert.ok(button.hidden);
  view='studio';
  updateStopControl();
  assert.equal(button.hidden,false);
  assert.equal(button.textContent,'실행 중지');
  await requestStop();
  assert.equal(calls.length,0);
  view='overview';runID=row.id;
  extra.demo=true;
  updateStopControl();
  assert.ok(button.hidden);
  extra.demo=false;
  confirmed=true;
  setLanguage('en');
  updateStopControl();
  assert.equal(button.textContent,'Stop run');
  const pending=requestStop();
  assert.equal(button.disabled,true);
  assert.equal(button.textContent,'Stopping…');
  await requestStop();
  assert.deepEqual(calls,[['stop-run',{id:'live'}]]);
  finish();
  await pending;
  assert.equal(button.disabled,true);
  row.status='interrupted';
  updateStopControl();
  assert.ok(button.hidden);
})().catch(e=>{console.error(e);process.exitCode=1});
""")

    def test_public_link_normalization_and_local_history(self):
        diagnostics = (STATIC / "diagnostics.js").read_text(encoding="utf8")
        launcher = (STATIC / "launcher.js").read_text(encoding="utf8")
        check_js(diagnostics + launcher[launcher.index("function recentCheckpoints()"):] + r"""
const esc=String;
assert.match(diagnosticCard('wbm_checksum'),/WBM 데이터 검증/);
assert.match(diagnosticCard('torch_no_cuda'),/CUDA를 지원하지/);
assert.ok(diagnosticCard('torch_no_cuda').includes('main/docs/first-run.md#cpu용-pytorch-교체'));
assert.doesNotMatch(diagnosticCard('gpu_unavailable'),/first-run.md/);
assert.match(diagnosticCard('gpu_unavailable'),/CUDA_VISIBLE_DEVICES/);
assert.doesNotMatch(diagnosticCard('gpu_memory')+diagnosticCard('gpu_unavailable'),/CPU/);
setLanguage('en');
assert.match(diagnosticCard('wbm_checksum'),/WBM data verification failed/);
assert.ok(diagnosticCard('torch_no_cuda').includes('english/docs/first-run.md#replace-cpu-only-pytorch'));
assert.match(diagnosticCard('gpu_unavailable'),/nvidia-smi/);
assert.equal(serverMessage('GPU 확인 실패, RuntimeError, 서버 터미널을 확인하세요.'),'GPU check failed (RuntimeError). Check the server terminal.');
setLanguage('ko');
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
