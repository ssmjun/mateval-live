"""Exercise the actual report scripts offline without browser dependencies."""
from pathlib import Path
import shutil
import subprocess
import unittest

STATIC = Path(__file__).resolve().parents[1] / "matfm_live" / "static"


@unittest.skipUnless(shutil.which("node"), "Node.js is optional")
class MaterialFilters(unittest.TestCase):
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
        subprocess.run(["node", "-"], input=code, text=True, check=True, timeout=15)

    def test_outcomes_and_missing_values(self):
        code = r"""
const assert = require('node:assert/strict');
const nodes = {};
const LIVE = false, window = globalThis;
const document = {getElementById: id => nodes[id] ??= {
  value:'', replaceChildren(){}, classList:{toggle(){}}
}};
const items=()=>[...jobs.values()], ix=()=>0, taskName=()=> 'WBM', modelName=()=> 'test';
const ready=()=>true, kind=()=> 'discovery', showView=()=>{};
const reportOf=()=>({status:'complete',metrics:{},energy_compatible:true});
""" + (STATIC / "viewer.js").read_text(encoding="utf8") + "\n" + (
            STATIC / "explorer.js"
        ).read_text(encoding="utf8") + r"""
const task={type:'task',task:'WBM',scope:'full',steps:500,protocol:{fmax:.02}};
absorb([task]);
assert.equal(frameBudget(task),501);
assert.equal(forceConverged(task,.03),false);
assert.equal(forceConverged({},.03),true);
const add=(id,result)=>absorb([
  {type:'crystal',id,name:id},{type:'result',id,...result}
]);
add('a',{target:0,hull:0});
add('b',{target:1,hull:1});
assert.equal(wbmTally(active).correct,2);
add('c',{target:1,hull:0});
add('d',{target:0,hull:1});
add('e',{target:1,hull:null,failure:'FIRE'});
add('f',{target:0,hull:null,excluded:true});
add('g',{target:1,hull:null});
assert.deepEqual(wbmTally(active),
  {done:7,tp:1,tn:1,fp:1,fn:1,correct:2,wrong:2,failed:1,excluded:1,unscored:1});
const panel = wbmOutcomeLinks(active);
const summary = wbmSummary(active);
for(const [mode,ids] of Object.entries({tp:'a',tn:'b',fp:'c',fn:'d',failed:'e',
    excluded:'f',unscored:'g',correct:'ab',wrong:'cd'})){
  assert.ok(panel.includes('data-outcome="'+mode+'"'));
  assert.ok(summary.includes('data-outcome="'+mode+'"'));
  openExplorer(0,mode);
  assert.equal($('mxPager').hidden,true);
  assert.equal($('mxResults').innerHTML.split('data-mx-row').length-1,ids.length);
  for(const id of ids)assert.ok($('mxResults').innerHTML.includes('<small>'+id+'</small>'));
}
for(let i=0;i<50;i++)add('n'+i,{target:i,hull:i});
openExplorer(0,'correct');
assert.equal($('mxResults').innerHTML.split('data-mx-row').length-1,30);
assert.equal($('mxNext').disabled,false);
assert.equal($('mxPager').hidden,false);
"""
        subprocess.run(["node", "-"], input=code, text=True, check=True, timeout=15)
