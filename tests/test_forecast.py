"""Live projections are descriptive and confined to one WBM event stream."""
from pathlib import Path
import shutil
import subprocess
import unittest

STATIC = Path(__file__).resolve().parents[1] / "matfm_live" / "static"


@unittest.skipUnless(shutil.which("node"), "Node.js is optional")
class LiveForecastTest(unittest.TestCase):
    def check_js(self, case):
        viewer = (STATIC / "viewer.js").read_text(encoding="utf8")
        code = (STATIC / "forecast.js").read_text(encoding="utf8") + """
const assert=require('node:assert/strict'), LIVE=true;
""" + viewer[viewer.index("const jobs ="):viewer.index("function isDiscovery(")] + """
function begin(job,total=60,scope='sample'){
  absorb([{job,type:'task',task:'WBM',scope,total}]);
  return jobs.get(job);
}
function append(j,hull,fields={},energy_convention='mp2020'){
  const job=j.key,id=job+'-'+j.crystals.length;
  absorb([{job,id,type:'crystal',energy_convention},
          {job,id,type:'result',target:0,hull,converged:true,...fields}]);
}
""" + case
        subprocess.run(["node", "-"], input=(STATIC / "locale.js").read_text(encoding="utf8") + code, text=True, check=True, timeout=12)

    def test_empirical_scenarios_and_target(self):
        self.check_js(r"""
const j=begin('discovery');
for(let i=0;i<29;i++)append(j,[-10,20,30][Math.floor(i/10)]);
assert.equal(forecastSummary(j,20),null);
append(j,30);
const p=forecastSummary(j,20);
assert.equal(p.summary,'예상 MAE 20.0 meV/atom');
assert.match(p.detail,/15\.0~25\.0/);
assert.match(p.detail,/3가지 경우 중 2가지/);
assert.doesNotMatch(p.detail,/확률|신뢰|%/);
assert.equal(p.warning,'');
assert.match(forecastSummary(j,0).detail,/0가지/);
for(const goal of [null,undefined,-1,NaN,Infinity,'30'])
  assert.doesNotMatch(forecastSummary(j,goal).detail,/목표/);
// Repainting the dashboard must not re-read the completed materials.
Object.defineProperty(j.crystals[0],'result',{get(){throw Error('rescanned')}});
assert.deepEqual(forecastSummary(j,20),p);
const other=begin('another');
for(let i=0;i<30;i++)append(other,0);
assert.equal(forecastSummary(other,20).summary,'예상 MAE 0.0 meV/atom');
assert.deepEqual(forecastSummary(j,20),p);
for(let i=0;i<30;i++)append(j,40);
assert.equal(forecastSummary(j,20),null);
""")

    def test_anomalies_and_unsupported_energies(self):
        self.check_js(r"""
const j=begin('discovery');
append(j,null,{failure:'broken'});
append(j,null,{excluded:true});
for(let i=0;i<30;i++)append(j,25,{converged:false});
const p=forecastSummary(j,null);
assert.match(p.summary,/25\.0/);
assert.match(p.detail,/유효 30개/);
assert.match(p.warning,/계산 실패 1개.*이상치 1개.*힘 미수렴/);
append(j,10);
assert.doesNotMatch(forecastSummary(j,null).warning,/미수렴/);
append(j,NaN);
assert.match(forecastSummary(j,null).warning,/수치 오류/);
assert.equal(forecastSummary(j,null).summary,'');
const preview=begin('preview',96,'preview');
for(let i=0;i<31;i++)append(preview,null,{},'mp_raw');
assert.equal(forecastSummary(preview,30),null);
append(preview,5200);
assert.match(forecastSummary(preview,null).warning,/에너지 이상치/);
const k=begin('full',256963,'full');
for(let i=0;i<37;i++)append(k,-40,{},'mp_raw');
assert.equal(forecastSummary(k,null).summary,'예상 MAE 40.0 meV/atom');
k.crystals.push(k.crystals[0]);
assert.match(forecastSummary(k,null).warning,/중복/);
assert.equal(forecastSummary(k,null).summary,'');
k.summary={};
assert.equal(forecastSummary(k,null),null);
assert.equal(forecastSummary({task:{task:'matbench_steels'}},30),null);
""")
