"""Exercise the actual report scripts offline without browser dependencies."""
from pathlib import Path
import shutil
import subprocess
import unittest

STATIC = Path(__file__).resolve().parents[1] / "matfm_live" / "static"


@unittest.skipUnless(shutil.which("node"), "Node.js is optional")
class MaterialFilters(unittest.TestCase):
    def test_wbm_mae_goals_use_the_audited_run_and_matching_leader(self):
        viewer = (STATIC / "viewer.js").read_text(encoding="utf8")
        script = (STATIC / "dashboard.js").read_text(encoding="utf8")
        code = viewer[:viewer.index("const jobs =")] + script[
            script.index("const wbmMaeTargets="):script.index("function disco(")
        ] + r"""
const assert = require('node:assert/strict');
const run={task:'WBM',kind:'discovery',status:'complete',scope:'wbm_full',
  unit:'meV/atom',n:256963,energy_compatible:true};
const result=(mae,overrides={})=>wbmProgress({...run,metrics:{mae},...overrides});
for(const [value,limit,gap] of [[55,null,5],[50,50,20],[30,30,10],[20,20,0],[0,20,0]]){
  const html=result(value);
  assert.match(html,/전체 256,963개/);
  assert.doesNotMatch(html,/차년|연차|년도|NaN|undefined/);
  if(limit)assert.ok(html.includes(limit+' meV/atom 이하 성능 달성'));
  else assert.doesNotMatch(html,/달성|충족/);
  if(gap){
    assert.ok(html.includes('<b>'+gap.toFixed(4)+' meV/atom</b>'));
    assert.doesNotMatch(html,/1위/);
  }else assert.match(html,/1위와 비교할 수 없어요/);
}
const leader={n:run.n,scope:run.scope,best:14,score:20,peers:57,as_of:'2026-12-22'};
const gap=result(20,{mae_reference:leader});
assert.match(gap,/2026-12-22 기준 WBM 전체 MAE 1위는 <b>14 meV\/atom/);
assert.match(gap,/약 6\.0000 meV\/atom/);
// The published full-set comparison uses rounded eV, independently of the actual score.
assert.match(result(14.2,{mae_reference:{...leader,score:14}}),/<b>공동 1위<\/b>/);
assert.match(result(13,{mae_reference:{...leader,score:13}}),/<b>1위<\/b>/);
for(const invalid of [{scope:'wbm_sample'},{n:96},{best:null},{score:NaN},{peers:0},{as_of:''}]){
  const html=result(20,{mae_reference:{...leader,...invalid}});
  assert.match(html,/1위와 비교할 수 없어요/);
  assert.doesNotMatch(html,/공동 1위|최고 기록|더 낮추면/);
}
for(const scope of ['wbm_subset','wbm_sample']){
  const base={scope,n:96,comparison:{board:{current:{mae:18}}}};
  const sample=result(32.52803161682126,base);
  assert.match(sample,/표본 96개/);
  assert.match(sample,/50 meV\/atom 이하 성능 달성/);
  assert.match(sample,/2\.5280 meV\/atom.*30 meV\/atom 이하/);
  const ref={...leader,scope,n:96,best:13.25,score:19.75};
  const ranked=result(ref.score,{...base,mae_reference:ref});
  assert.match(ranked,/같은 표본 MAE 1위는 <b>13\.2500 meV\/atom/);
  assert.match(ranked,/약 6\.5000 meV\/atom/);
  assert.match(result(20,{...base,mae_reference:leader}),/1위와 비교할 수 없어요/);
  assert.match(result(20,{...base,mae_reference:{...ref,best:19.999999,score:20}}),
    /0\.0001 meV\/atom 미만/);
}
const missing=result(25,{metrics:{mae:25,missing_preds:3}});
assert.match(missing,/유효 256,960 \/ 256,963개/);
const near=result(30.000001);
assert.match(near,/50 meV\/atom 이하 성능 달성/);
assert.match(near,/0\.0001 meV\/atom 미만/);
assert.doesNotMatch(near,/30 meV\/atom 이하 성능 달성|0\.0000 meV/);
for(const x of [-1,null,undefined,NaN,Infinity,'25'])assert.equal(result(x),'');
for(const invalid of [{energy_compatible:false},{task:'matbench_mp_e_form'},{kind:'regression'},
  {unit:'eV/atom'},{status:'partial'},{status:'invalid'},{n:3},{scope:'unknown'},
  {metrics:{mae:10,missing_preds:256963}},{metrics:{mae:10,missing_preds:-1}}])
  assert.equal(result(10,invalid),'');
"""
        subprocess.run(["node", "-"], input=(STATIC / "locale.js").read_text(encoding="utf8") + code, text=True, check=True, timeout=15)

    def test_wbm_coverage_and_visible_sample_comparison(self):
        viewer = (STATIC / "viewer.js").read_text(encoding="utf8")
        script = (STATIC / "dashboard.js").read_text(encoding="utf8")
        code = viewer[:viewer.index("const jobs =")] + script[
            script.index("function rankBadge("):script.index("const boardMetrics=")
        ] + script[script.index("const wbmMaeTargets="):script.index("function referenceCard(")] + r"""
const assert = require('node:assert/strict');
for(const n of [null,undefined,NaN,0,-1,1.5,'96',256964])assert.equal(wbmCoverage(n),'');
assert.match(wbmCoverage(1),/0\.0004%.*부분 평가/);
assert.match(wbmCoverage(96),/0\.0374% \(96개\).*부분 평가/);
assert.match(wbmCoverage(256962),/99\.9996%.*부분 평가/);
assert.equal(wbmCoverage(256963),'WBM 전체 평가 100% (256,963개)');

const reportOf=j=>j.report, ready=j=>j.report.status==='complete', ix=()=>0;
const mLabels={},fmt=()=>'',wbmSummary=()=>'',quickRanks=()=>'',discoveryScope=()=>'';
const modelName=()=>'',duration=()=>0,formatTime=()=>'';
const ref={rank:42,total:58,peers:57,score:.8};
const comparison={as_of:'2026-12-22',matched:{...ref,rank:54},ranks:{sample_f1:ref}};
const sample={status:'complete',scope:'wbm_subset',n:96,energy_compatible:true,
  task:'WBM',kind:'discovery',unit:'meV/atom',metrics:{f1:.8,mae:32.528,tp:8,tn:84,fp:2,fn:2},comparison};
const job={task:{scope:'preview',steps:80},meta:{},report:sample};
const headline=wbmHeadline(job,false);
assert.match(headline,/표본 순위.*54위.*\/ 58/s);
assert.doesNotMatch(headline,/42위/);
for(const scope of ['wbm_sample','wbm_subset']){
  const note=sampleRankNote({...sample,scope});
  assert.match(note,/공식 고유 원형 F1 표.*42위 \/ 58/);
  assert.match(note,/전체 순위로 볼 수 없어요/);
  assert.doesNotMatch(note,/54위/);
}
for(const print of [false,true]){
  const html=disco(job,print);
  if(print){
    assert.ok(html.includes('DFT 판단: 불안정, 모델 판단: 안정 (FP) 2건'));
    assert.doesNotMatch(html,/data-samples=|data-job=/);
    assert.match(html,/DFT 기준면/);
  }else{
    const [main,details]=html.split('<details');
    assert.match(main,/data-samples="0">물질별 분석/);
    assert.doesNotMatch(main,/구조 보기|data-job=/);
    assert.doesNotMatch(main,/DFT 기준면/);
    assert.match(details,/세부 지표와 평가 기준.*DFT 기준면/s);
  }
  assert.equal(html.split('class="sampleRankNote"').length-1,1);
  assert.match(html.split('<details')[0],/0\.0374%.*54위.*42위 \/ 58/s);
}
const fallback={...sample,comparison:{...comparison,matched:undefined}};
assert.doesNotMatch(wbmHeadline({...job,report:fallback},false),/wbmRank|42위|54위/);
assert.match(sampleRankNote(fallback),/2026-12-22 기준.*42위 \/ 58/);
for(const changes of [{scope:'wbm_full',n:256963},{metrics:{f1:null}},
  {energy_compatible:false},{comparison:null},{comparison:{ranks:{}}}])
  assert.equal(sampleRankNote({...sample,...changes}),'');
"""
        subprocess.run(["node", "-"], input=(STATIC / "locale.js").read_text(encoding="utf8") + code, text=True, check=True, timeout=15)

    def test_metric_sort_rank_ties_and_missing_values(self):
        script = (STATIC / "dashboard.js").read_text(encoding="utf8")
        code = script[script.index("const boardMetrics="):script.index("function showBoard(")] + r"""
const assert = require('node:assert/strict');
assert.deepEqual(boardMetrics.map(m=>m.key),['score','mae','precision','recall','accuracy']);
assert.deepEqual(publicMetrics.cps.map(m=>m.key),['cps','score','rmsd_auc','kappa_srme']);
assert.equal(publicMetrics.md[0].key,'cmds');
for(const metric of [...boardMetrics,...publicMetrics.cps,...publicMetrics.md]){
  const lower=['mae','vdos_error','adf_error','pressure_mae','run_time_sec','kappa_srme'].includes(metric.key);
  for(const reverse of [true,false]){
    const input=[null,0.2,0.1,0.3,0.1,NaN,0.3].map(v=>({[metric.key]:v}));
    const {ordered,count}=orderBoard(input,metric,reverse);
    assert.equal(count,5);
    assert.deepEqual(ordered.slice(0,5).map(m=>m[metric.key]),lower!==reverse
      ?[.1,.1,.2,.3,.3]:[.3,.3,.2,.1,.1]);
    assert.deepEqual(ordered.map(m=>m.rank),reverse?[4,4,3,1,1,null,null]:[1,1,3,4,4,null,null]);
    assert.deepEqual(ordered.map(m=>m.tied),[true,true,false,true,true,false,false]);
  }
}
"""
        subprocess.run(["node", "-"], input=(STATIC / "locale.js").read_text(encoding="utf8") + code, text=True, check=True, timeout=15)

    def test_comparison_separates_final_energy_from_force_and_missing_results(self):
        viewer = (STATIC / "viewer.js").read_text(encoding="utf8")
        code = viewer[:viewer.index("const jobs =")] + r"""
const assert = require('node:assert/strict');
assert.equal(forceConverged({protocol:{fmax:.05}},.05),false);
assert.equal(forceConverged({},.05),true);
for(const [target,hull,key] of [[0,0,'tp'],[.001,0,'fp'],[0,.001,'fn'],[.001,.001,'tn']]){
  const result={target,hull};
  const name=n=>n>0?'불안정':'안정';
  assert.equal(wbmOutcome(result),key);
  assert.equal(wbmLabels[key],'DFT 판단: '+name(target)+', 모델 판단: '+name(hull));
  assert.ok(wbmBadge(result).includes(wbmLabels[key]));
  assert.equal(wbmComparison({...result,converged:true}),wbmComparison({...result,converged:false}));
  assert.ok(wbmComparison(result).includes('DFT 계산에서는 이 물질을 <b>'+name(target)+'</b>'));
  assert.ok(wbmComparison(result).includes('모델은 최종적으로 <b>'+name(hull)+'</b>'));
}
assert.ok(Number(signed(.001))>0 && Number(signed(-.001))<0);
assert.match(wbmComparison({target:19.68,hull:-67.2642}),/불안정.*\+19\.68.*모델.*안정.*-67\.26/);
assert.match(wbmComparison({failure:'MP2020',converged:true}),/보정에 실패/);
assert.equal(wbmComparison(null),'');
for(const result of [{failure:'FIRE'},{excluded:true},{target:null},{hull:null},{hull:NaN}]){
  const text=wbmComparison({target:1,hull:-1,...result});
  assert.doesNotMatch(text,/예측했|<b>안정|<b>불안정/);
}
"""
        subprocess.run(["node", "-"], input=(STATIC / "locale.js").read_text(encoding="utf8") + code, text=True, check=True, timeout=15)

    def test_live_wbm_steps_and_provisional_structure_score(self):
        dashboard = (STATIC / "dashboard.js").read_text(encoding="utf8")
        viewer = (STATIC / "viewer.js").read_text(encoding="utf8")
        source = (STATIC / "locale.js").read_text(encoding="utf8") + viewer[:viewer.index("const jobs =")]
        source += (STATIC / "flow.js").read_text(encoding="utf8")
        source += dashboard[dashboard.index("function structureSummary("):dashboard.index("function disco(")]
        code = r"""
const assert=require('node:assert/strict');
const statusNames={running:'진행 중',queued:'대기',complete:'완료',interrupted:'중단'};
const isDiscovery=()=>true,ix=()=>0,ready=j=>j.status==='complete';
const reportOf=j=>j,wbmTally=j=>j.tally;
const job={raw:[],crystals:[],task:{total:3},status:'queued',tally:{done:0,matched:0,aucSum:0}};
const stage=()=>taskFlow(job);
assert.doesNotMatch(stage(),/aria-current/);
job.status='running';
function current(label){
  const html=stage();
  assert.equal(html.split('aria-current="step"').length,2);
  assert.ok(html.split('aria-current="step"')[1].split('</b>')[0].includes(label));
  assert.equal(html.split('진행 중').length,2);
}
current('모델과 데이터 준비');
assert.equal(structureSummary(job),'');
job.raw.push({stage:'relax'});
current('물질별 구조 최적화와 DFT 비교');
job.tally.done=1;
assert.match(structureSummary(job),/잠정.*비교할 수 있는 물질이 없어요/s);
job.tally={done:2,matched:1,aucSum:.75};
assert.match(stage(),/2 \/ 3개 처리/);
assert.match(structureSummary(job),/RMSD AUC.*0\.3750.*잠정/s);
assert.match(stage(),/대기<\/span>\s*<div><b>최종 점수 검증/);
job.status='interrupted';
assert.doesNotMatch(stage(),/진행 중/);
assert.match(stage(),/중단.*미실행/s);
assert.equal(structureSummary(job),'');
job.status='running';job.tally.done=3;
current('최종 점수 검증');
job.status='complete';job.metrics={rmsd_auc:.1234};job.energy_compatible=true;
assert.doesNotMatch(stage(),/진행 중|대기/);
assert.match(structureSummary(job),/0\.1234/);
assert.doesNotMatch(structureSummary(job),/잠정/);
"""
        subprocess.run(["node", "-"], input=source + code, text=True, check=True, timeout=15)

    def run_explorer(self, checks):
        code = r"""
const assert = require('node:assert/strict');
const nodes = {};
const LIVE = false, window = globalThis;
const document = {getElementById: id => nodes[id] ??= {
  value:'', style:{}, querySelector:()=>({open:false}), setAttribute(k,v){this[k]=v},
  removeAttribute(k){delete this[k]}, replaceChildren(){}, scrollIntoView(){}, classList:{toggle(){}}
}};
const items=()=>[...jobs.values()], ix=()=>0, taskName=()=> 'WBM', taskID=taskName, modelName=()=> 'test';
const ready=()=>true, kind=j=>isDiscovery(j)?'discovery':'regression', showView=()=>{};
const scoreTiles=()=>''; // Full score panels are exercised in the packaged demo.
const reportOf=()=>({status:'complete',metrics:{},energy_compatible:true});
""" + (STATIC / "viewer.js").read_text(encoding="utf8") + "\n" + (
            STATIC / "explorer.js"
        ).read_text(encoding="utf8") + r"""
const task={type:'task',task:'WBM',scope:'full',steps:500,protocol:{fmax:.02}};
absorb([task]);
assert.equal(frameBudget(task),501);
assert.equal(forceConverged(task,.03),false);
assert.equal(forceConverged({},.03),true);
const ids=()=>Array.from($('mxResults').innerHTML.matchAll(/<td><b>.*?<\/b><small>(.*?)<\/small>/g),m=>m[1]);
const add=(id,result)=>absorb([
  {type:'crystal',id,name:id},{type:'result',id,rms:.01,auc:.8,...result}
]);
""" + checks
        subprocess.run(["node", "-"], input=(STATIC / "locale.js").read_text(encoding="utf8") + code, text=True, check=True, timeout=15)

    def test_outcomes_and_missing_values(self):
        self.run_explorer(r"""
add('a',{target:0,hull:0,rms:.09,auc:0});
add('b',{target:1,hull:1,rms:null,auc:0,converged:true});
assert.equal(wbmTally(active).correct,2);
add('c',{target:1,hull:0});
add('d',{target:0,hull:1});
add('e',{target:1,hull:null,failure:'FIRE',rms:null,auc:0});
add('f',{target:0,hull:null,excluded:true});
add('g',{target:1,hull:null});
assert.deepEqual(wbmTally(active),
  {done:7,tp:1,tn:1,fp:1,fn:1,correct:2,wrong:2,failed:1,excluded:1,unscored:1,matched:5,aucSum:3.2});
const panel = wbmOutcomeLinks(active);
const summary = wbmSummary(active);
for(const text of [panel,summary]){
  assert.match(text,/판정 불일치/);
  assert.match(text,/판정 일치/);
  for(const key of ['tp','tn','fp','fn'])assert.ok(text.includes(wbmLabels[key]));
  assert.doesNotMatch(text,/틀린 물질|맞힌 물질|(?:DFT|모델) (?:불)?안정/);
}
assert.ok(panel.includes('title="DFT 판단: 불안정, 모델 판단: 안정 (FP)"'));
const skipped={task,crystals:[{result:{target:0,hull:null}}]};
assert.doesNotMatch(wbmOutcomeLinks(skipped),/data-outcome="(tp|tn|fp|fn|correct|wrong)"/);
assert.match(wbmOutcomeLinks(skipped),/안정성 미평가/);
for(const [mode,ids] of Object.entries({tp:'a',tn:'b',fp:'c',fn:'d',failed:'e',
    excluded:'f',unscored:'g',correct:'ab',wrong:'cd'})){
  assert.ok(panel.includes('data-outcome="'+mode+'"'));
  assert.ok(summary.includes('data-outcome="'+mode+'"'));
  openExplorer(0,mode);
  if(mode==='fp'){
    assert.equal($('mxTotal').textContent,'DFT 판단: 불안정, 모델 판단: 안정 1건');
    assert.ok($('mxResults').innerHTML.includes('+1.00 meV/atom<small>DFT 판단: 불안정</small>'));
    assert.ok($('mxResults').innerHTML.includes('0.00 meV/atom<small>모델 판단: 안정</small>'));
  }
  if(['failed','excluded','unscored'].includes(mode))
    assert.doesNotMatch($('mxResults').innerHTML,/모델 판단:|— meV\/atom/);
  assert.equal($('mxPager').hidden,true);
  assert.equal($('mxResults').innerHTML.split('data-mx-row').length-1,ids.length);
  for(const id of ids)assert.ok($('mxResults').innerHTML.includes('<small>'+id+'</small>'));
}
// Both a and b scored zero. Only b lacks a comparison, even though its forces converged.
renderExplorer();
openExplorer(0,'unmatched');
assert.equal($('mxTotal').textContent,'구조 비교 불가 1건');
assert.match($('mxResults').innerHTML,/<small>b<\/small>.*DFT 판단: 불안정, 모델 판단: 불안정.*구조 비교 불가/s);
assert.doesNotMatch($('mxResults').innerHTML,/계산 실패|힘 미수렴/);
assert.equal($('mxStructureNote').hidden,false);
assert.match($('explorer').innerHTML,/원자 위치.*구조 점수는 0점.*안정성 판정과 힘 수렴/);
current=1;drawCrystals();
assert.match($('crystalNote').innerHTML,/최종 힘 기준 충족.*구조 비교 불가.*원자 위치/);
assert.doesNotMatch($('crystalNote').innerHTML,/정규화 RMSD/);
openExplorer(0,'tp');
assert.equal($('mxStructureNote').hidden,true);
assert.doesNotMatch($('mxResults').innerHTML,/구조 비교 불가/);
current=0;drawCrystals();
assert.match($('crystalNote').innerHTML,/정규화 RMSD 0\.0900/);
assert.doesNotMatch($('crystalNote').innerHTML,/구조 비교 불가/);
setLanguage('en');renderExplorer();
openExplorer(0,'unmatched');
assert.match($('mxResults').innerHTML,/Structure comparison unavailable/);
assert.match($('explorer').innerHTML,/atom by atom.*structure score is 0/);
for(let i=0;i<50;i++)add('n'+i,{target:i,hull:i});
openExplorer(0,'correct');
assert.equal($('mxResults').innerHTML.split('data-mx-row').length-1,30);
assert.equal($('mxNext').disabled,false);
assert.equal($('mxPager').hidden,false);
""")

    def test_explorer_sorts_signed_numbers_before_paging_and_keeps_missing_last(self):
        self.run_explorer(r"""
add('a',{target:10,hull:-2});
add('b',{target:-15,hull:-10});
add('c',{target:2,hull:18});
add('d',{target:12,hull:111,excluded:true});
add('e',{target:null,hull:null,failure:'FIRE'});
renderExplorer();
assert.equal($('explorer').innerHTML.match(/data-mx-sort=/g).length,3);
assert.equal($('mxErrorHeader')['aria-sort'],'descending');
assert.match($('mxReference').innerHTML,/DFT ΔE.*↕/);
assert.match($('mxReference')['aria-label'],/DFT ΔE.*작은 값부터 정렬/);
assert.deepEqual(ids(),['c','a','b','d','e']);
$('mxError').onclick();
assert.equal($('mxErrorHeader')['aria-sort'],'ascending');
assert.deepEqual(ids(),['b','a','c','d','e']);
$('mxReference').onclick();
assert.equal($('mxErrorHeader')['aria-sort'],undefined);
assert.equal($('mxReferenceHeader')['aria-sort'],'ascending');
assert.match($('mxReference')['aria-label'],/DFT ΔE.*큰 값부터 정렬/);
assert.deepEqual(ids(),['b','c','a','d','e']);
$('mxReference').onclick();
assert.deepEqual(ids(),['d','a','c','b','e']);
$('mxPrediction').onclick();
assert.deepEqual(ids(),['b','a','c','d','e']);
$('mxPrediction').onclick();
assert.deepEqual(ids(),['c','a','b','d','e']);
setLanguage('en');renderExplorer();
assert.match($('mxPrediction').innerHTML,/Model ΔE.*↓/);
assert.equal($('mxPredictionHeader')['aria-sort'],'descending');
assert.deepEqual(ids(),['c','a','b','d','e']);
let csv,selected;
const csvEscape=x=>String(x??''), download=(name,body)=>{csv=body};
$('mxExport').onclick();
const order=ids();
csv.text().then(text=>assert.deepEqual(text.trim().split('\r\n').slice(1).map(row=>row.split(',')[9]),order));
choose=(job,pos)=>{selected=active.crystals[pos].id};
$('mxResults').onclick({target:{closest:()=>({dataset:{mxRow:'0'}})}});
assert.equal(selected,'c');
openExplorer(0,'correct');
for(let i=0;i<35;i++)add('n'+i,{target:i,hull:i});
renderExplorer();
assert.equal(ids()[0],'n34');
$('mxNext').onclick();
assert.equal($('mxPage').textContent,'2 / 2');
$('mxReference').onclick();
assert.equal($('mxPage').textContent,'1 / 2');
assert.equal(ids()[0],'b');
$('mxFind').value='n';
$('mxReference').onclick();
assert.equal(ids()[0],'n34');
assert.equal($('mxFind').value,'n');
assert.match($('mxTotal').textContent,/Decision match 35/);
$('mxClear').onclick();
assert.equal($('mxErrorHeader')['aria-sort'],'descending');
assert.equal(ids()[0],'c');
""")

    def test_explorer_sorts_per_task_without_changing_large_error_filter(self):
        self.run_explorer(r"""
const mbReference=()=> 'Test', mbUnit=()=> 'MPa';
add('a',{target:10,hull:-2});
add('b',{target:-15,hull:-10});
const points=Array.from({length:20},(_,i)=>({id:'m'+i,name:'X',y:100+i,pred:100+2*i}));
absorb([{job:'reg',type:'task',task:'steels',unit:'MPa'},{job:'reg',type:'fold',fold:1,points}]);
renderExplorer();
$('mxReference').onclick();
assert.deepEqual(ids().slice(0,4),['b','m0','a','m1']);
$('mxOrder').value='group';$('mxOrder').onchange();
assert.deepEqual(ids().slice(0,4),['b','a','m0','m1']);
openExplorer(1,'large');
assert.deepEqual(ids(),['m19']);
$('mxPrediction').onclick();
assert.deepEqual(ids(),['m19']);
""")
