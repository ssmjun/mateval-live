"""Run the same event reader and diagnostic logic used in Studio and offline reports."""
from pathlib import Path
import shutil
import subprocess
import unittest

STATIC = Path(__file__).resolve().parents[1] / "matfm_live" / "static"


@unittest.skipUnless(shutil.which("node"), "Node.js is optional")
class WeaknessTest(unittest.TestCase):
    def check_script(self, source):
        viewer = (STATIC / "viewer.js").read_text(encoding="utf8")
        code = "const assert=require('node:assert/strict'), LIVE=false, ready=j=>!!j.summary;\n"
        code += viewer[:viewer.index("function progress(")]
        for name in ("targets.js", "weakness.js"):
            code += (STATIC / name).read_text(encoding="utf8") + "\n"
        subprocess.run(["node", "-"], input=(STATIC / "locale.js").read_text(encoding="utf8") + code + source, text=True, check=True, timeout=15)

    def test_convergence_boundary_elements_and_dft_space_group(self):
        self.check_script(r"""
absorb([{type:'task',task:'WBM'}]);
const j=jobs.get('0');
assert.equal(weaknessAnalysis(j),null);
for (let i=0;i<10;i++){
  const high=i<5, id='wbm-'+i;
  const target=high?20:21;
  absorb([{type:'crystal',id,name:high?'Fe2O3':'SiO2',symbols:i===0?['Fe','Fe','O']:[]},
          {type:'result',id,target,hull:high?0:22,converged:!high,
           symmetry:[[1,high?186:22,2,0],null]}]);
}
for (const props of [{failure:'bad'},{excluded:true},{hull:null},{target:null}])
  absorb([{type:'crystal',id:'excluded'},{type:'result',target:50,hull:-400,...props}]);
absorb([{type:'summary'}]);
const r=weaknessAnalysis(j);
assert.equal(weaknessAnalysis(j),r);
assert.match(r.summary,/판정이 다른 5개 모두/);
const text=r.html.replace(/<[^>]+>/g,' ').replace(/\s+/g,' ');
assert.match(text,/전체 10 10\.50 5개 \(50\.0%\)/);
for(const key of ['힘 미수렴','경계 안','Fe 포함','DFT 공간군 186'])
  assert.ok(text.includes(key+' 5 20.00 5개 (100.0%)'),text);
assert.match(text,/힘 수렴 5 1\.00 0개/);
assert.match(text,/비교할 수 없는 예측 4개/);
assert.doesNotMatch(text,/O 포함|NaN|undefined/);
assert.equal(r.html.match(/data-inspect=/g).length,3);
assert.doesNotMatch(r.html,/data-fold|excluded/);
""")

    def test_small_sample_and_missing_predictions(self):
        self.check_script(r"""
const j={task:{task:'WBM'},summary:{},crystals:[
  {id:'large',name:'NaCl',result:{target:40,hull:110,converged:true}},
  {id:'x"><img>',name:'NiO',result:{target:0,hull:1,converged:false}}]};
const {html}=weaknessAnalysis(j);
assert.match(html,/각각 5개/);
assert.doesNotMatch(html,/힘 미수렴|Ni 포함|<img>/);
assert.ok(html.indexOf('data-inspect="x&quot;&gt;&lt;img&gt;"')<html.indexOf('data-inspect="large"'));
const empty=weaknessAnalysis({...j,crystals:[{id:'a',result:{failure:'bad'}}]});
assert.equal(empty.html,'');
assert.match(empty.summary,/예측이 없어요/);
""")

    def test_matbench_fold_drilldown_and_class_threshold(self):
        self.check_script(r"""
for (const [job,task] of [['reg','matbench_steels'],['cls','matbench_glass']]){
  absorb([{job,type:'task',task}]);
  for(const fold of [1,2]){
    const points=Array.from({length:5},(_,i)=>({
      id:job+'-'+fold+'-'+i,name:fold===1?'Li2O':'NiO',
      y:job==='reg'?5:0,pred:job==='reg'?(fold===1?5:9):(fold===1?.5:.51)
    }));
    absorb([{job,type:'fold',fold,points}]);
  }
  absorb([{job,type:'summary'}]);
}
const reg=weaknessAnalysis(jobs.get('reg')), cls=weaknessAnalysis(jobs.get('cls'));
assert.match(reg.summary,/2번 폴드 \(시료 5개\), MAE 4\.00 MPa/);
assert.match(reg.html,/data-inspect="reg-2-0" data-fold="2"/);
assert.doesNotMatch(reg.html,/판정 불일치/);
assert.match(cls.summary,/오분류율 100\.0%/);
assert.match(cls.html,/5개 \(50\.0%\)/);
assert.doesNotMatch(cls.html,/MAE|cls-1-/);
assert.match(cls.html,/Ni 포함/);
""")
