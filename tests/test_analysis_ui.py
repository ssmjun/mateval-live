"""State transitions for the collapsed Studio panel, without a browser or network."""
from pathlib import Path
import shutil
import subprocess
import unittest

STATIC = Path(__file__).resolve().parents[1] / "matfm_live" / "static"


@unittest.skipUnless(shutil.which("node"), "Node.js is optional")
class AnalysisPanelTest(unittest.TestCase):
    def test_completed_only_pins_goals_and_stale_responses(self):
        source = (STATIC / 'analysis.js').read_text(encoding='utf8')
        script = r"""
const assert = require('node:assert/strict');
const nodes={}, storage=new Map(), localStorage={
    getItem:k=>storage.get(k),setItem:(k,v)=>storage.set(k,v)
};
const $=id=>nodes[id]??={
  id,hidden:true,value:'',children:[],classList:{toggle(){}},querySelector:()=>$('compareButton'),
  setAttribute(k,v){this[k]=v},replaceChildren(){this.innerHTML=''},
  elements:{namedItem:k=>$('input-'+k)}
};
const one={task:{task:'WBM'},crystals:[]}, items=()=>[one], wbms=items;
const esc=s=>String(s??'').replaceAll('<','&lt;'),number=String,metricVal=(k,x)=>String(x);
const ix=()=>0,isDiscovery=()=>true,taskID=()=> 'WBM',taskName=taskID,kind=()=> 'discovery';
const overview=()=>{},localBoard=()=>null,pill=String,mLabels={mae:'MAE'};
const weaknessAnalysis=()=>({summary:'힘 미수렴',html:'<b>53.89</b>'});
const forecastSummary=()=>({summary:'예상 MAE 31',detail:'유효 30개',warning:''});
let fetching=true,runID='new';
const ready=()=>!fetching,reportOf=()=>({status:fetching?'running':'complete',metrics:{mae:25}});
const studio=true,extra={},config={runs:['new','old'].map(id=>({id,status:'complete'}))};
const historyLabel=()=>({title:'<img>',date:'2026'});
let pending=[],requests=[];
const callAPI=(path,payload)=>new Promise(resolve=>{
  assert.equal(path,'compare');requests.push(payload);pending.push(resolve);
});
const switchTo=mode=>$('analysisModes').onclick({target:{closest:()=>({dataset:{mode}})}});
const tick=()=>new Promise(resolve=>setImmediate(resolve));
""" + source + r"""
(async()=>{
  // Even a scripted click while polling cannot start a comparison.
  analysisPanel.update();
  assert.equal($('analysisToggle').hidden,true);
  assert.equal($('forecastPanel').hidden,false);
  $('analysisToggle').onclick();
  assert.equal(requests.length,0);
  fetching=false;
  analysisPanel.finished('complete');
  analysisPanel.update();
  assert.equal($('forecastPanel').hidden,true);
  assert.equal($('analysisPanel').hidden,true);
  $('analysisToggle').onclick();
  assert.match($('analysisBody').innerHTML,/53.89/);
  assert.equal(requests.length,0);
  switchTo('goals');
  Object.assign($('input-mae'),{value:'30',valueAsNumber:30});
  $('saveGoals').onsubmit({preventDefault(){},currentTarget:$('saveGoals')});
  assert.equal(analysisPanel.maeGoal(),30);
  assert.match($('analysisBody').innerHTML,/달성/);
  $('baselineChoice').value='previous';
  switchTo('pair');
  assert.deepEqual(requests[0],{current:'new',baseline:'previous',task:'WBM'});
  const result={current_id:'new',baseline_id:'old',task:'WBM',paired:3,unit:'meV/atom',
    metrics:{mae:{current:25,baseline:35,delta:-10}}};
  pending.shift()(result);await tick();
  assert.match($('pairReport').innerHTML,/개선/);
  assert.doesNotMatch($('pairReport').innerHTML,/<img>/);
  $('pinChoice').onclick();
  assert.equal(JSON.parse(storage.get('mateval.analysis.WBM')).pin,'old');
  switchTo('weak');switchTo('pair');
  assert.equal(requests.at(-1).baseline,'old');
  analysisPanel.reset();
  $('pairReport').innerHTML='next run';
  pending.shift()(result);await tick();
  assert.equal($('pairReport').innerHTML,'next run');
  // A finished task inside an interrupted run must not enable local comparison.
  analysisPanel.finished('interrupted');analysisPanel.update();$('analysisToggle').onclick();
  assert.equal($('compareButton').hidden,true);
  assert.equal(requests.length,2);
})();
"""
        subprocess.run(["node", "-"], input=(STATIC / "locale.js").read_text(encoding="utf8") + script, text=True, check=True, timeout=10)

    def test_sources_bundled_in_offline_examples(self):
        import zipfile
        media = STATIC.parents[1] / 'docs' / 'media'
        for name in ('MatEval-Live-Preview', 'MatEval-Example'):
            with zipfile.ZipFile(media / (name+'.zip')) as bundle:
                html = bundle.read(name+'.html')
            for filename in ('analysis.js', 'forecast.js', 'weakness.js', 'analysis.css'):
                with self.subTest(name=name, filename=filename):
                    self.assertEqual(html.count((STATIC / filename).read_bytes()), 1)
