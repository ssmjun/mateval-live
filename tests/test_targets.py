"""Matbench v0.1 target columns, references and the class probability boundary."""
import json
from pathlib import Path
import shutil
import subprocess
import unittest

from matfm_live.matbench_runner import CLASSIFICATION, TASKS
from matfm_live.record import page

STATIC = Path(__file__).resolve().parents[1] / "matfm_live" / "static"


class TargetLabels(unittest.TestCase):
    def test_embedded_in_live_and_saved_reports(self):
        for live in (False, True):
            html = page([], live=live)
            self.assertNotIn("%%targets.js%%", html)
            self.assertLess(html.index("const mbTargets="), html.index("function initMB()"))

    @unittest.skipUnless(shutil.which("node"), "Node.js is optional")
    def test_catalog_and_detail(self):
        targets = (STATIC / "targets.js").read_text(encoding="utf8")
        viewer = (STATIC / "viewer.js").read_text(encoding="utf8")
        detail = viewer[viewer.index("// Matbench: keep fold scores"):viewer.index("$('save').onclick")]
        checks = r"""
const assert=require('node:assert/strict');
const experimental=['steels','glass','expt_gap','expt_is_metal'];
assert.equal(Object.keys(mbTargets).length,13);
const nodes={};
const $=id=>nodes[id]??=(Object.create(null));
const fixed=(n,d)=>n.toFixed(d),esc=String,number=String,setupPlot=()=>{};
let active,query='';
for(const [task, [unit,cls]] of Object.entries(registry)){
  const slug=task.slice('matbench_'.length);
  active={task:{task,unit,metric:cls?'ROC AUC':'MAE'}};
  const t=mbTarget(active);
  assert.ok(t.label && t.column && t.origin);
  assert.equal(t,mbTarget(slug));
  assert.equal(t,mbTarget({queued:{task}}));
  assert.equal(t,mbTarget({meta:{task}}));
  assert.equal(t.unit,unit);
  assert.equal(Boolean(t.classes),cls);
  assert.equal(t.input,experimental.includes(slug)?'조성':'결정 구조');
  assert.equal(t.source,experimental.includes(slug)?'실험':['phonons','dielectric'].includes(slug)?'DFPT':'DFT');
  initMB();
  const html=$('content').innerHTML;
  assert.ok(html.includes(mbReference(active)));
  assert.doesNotMatch(html,/실측값|undefined/);
  if(cls){
    const glass=slug==='glass';
    assert.equal(mbReference(active),t.source+' 분류');
    assert.equal(mbClass(active,true),glass?'완전 비정질':'금속');
    assert.equal(mbClass(active,0),glass?'완전 비정질 아님':'비금속');
    assert.equal(mbProbability(active),glass?'완전 비정질 형성 확률':'금속 확률');
    assert.ok(mbLegend(active).includes(mbClass(active,1)));
    assert.ok(mbLegend(active).includes(mbClass(active,false)));
    assert.match(html,/ROC AUC.*확률.*0\.5를 초과/);
    for(const pred of [0.4999,0.5,0.5001,1]){
      visiblePoints=[{fold:1,name:'AB',id:'one',pred,y:1,err:1-pred}];
      fillRows();
      assert.ok($('errors').innerHTML.includes('<td>'+mbClass(active,pred>0.5)+'</td>'));
    }
  }else{
    assert.equal(mbReference(active),t.source==='실험'?'실험값':t.source+' 계산값');
    assert.ok(html.includes(mbUnit(active)));
    assert.doesNotMatch(html,/ROC AUC/);
  }
}
assert.equal(mbTarget('WBM'),undefined);
assert.equal(mbTarget('__proto__'),undefined);
assert.equal(mbReference('unknown'),'기준값');
assert.equal(mbClass('glass',null),'—');
assert.equal(mbUnit('phonons'),'cm⁻¹');
assert.equal(mbUnit('dielectric'),'무차원');
assert.equal(mbTarget('mp_e_form').unit,'eV/atom');
assert.equal(mbTarget('perovskites').unit,'eV/unit cell');
assert.equal(mbDisplayProbability(0.500001),'> 0.500');
assert.equal(mbDisplayProbability(0.5),'0.500');
"""
        registry = {name: [unit, name in CLASSIFICATION] for name, (unit, _, _) in TASKS.items()}
        code = targets + "\n" + detail + "\nconst registry=" + json.dumps(registry) + ";\n" + checks
        subprocess.run(["node", "-"], input=(STATIC / "locale.js").read_text(encoding="utf8") + code, text=True, timeout=15, check=True)
