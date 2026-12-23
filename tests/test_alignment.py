"""Check periodic correspondence and the two rendering coordinate systems."""
from pathlib import Path
import shutil
import subprocess
import unittest

STATIC = Path(__file__).resolve().parents[1] / "matfm_live" / "static"


@unittest.skipUnless(shutil.which("node"), "Node.js is optional")
class AlignmentTests(unittest.TestCase):
    def run_js(self, checks):
        source = (STATIC / "alignment.js").read_text(encoding="utf8")
        helpers = r"""
const assert=require('node:assert/strict');
const close=(a,b)=>assert.ok(Math.abs(a-b)<1e-8, a+' != '+b);
const cube=a=>[[a,0,0],[0,a,0],[0,0,a]];
const distance=(a,b)=>Math.hypot(...a.map((x,i)=>x-b[i]));
"""
        subprocess.run(["node", "-"], input=source + helpers + checks, text=True, check=True)

    def test_reordered_translated_rotated_and_rebased(self):
        self.run_js(r"""
const frame={cell:[[4,0,0],[0,5,0],[0,0,6]], xyz:[[0,0,0],[1,2,3],[3,1,4],[2,3,5]]};
const symbols=['Ca','O','O','Mg'];
// Rotate 90 degrees, replace a by a+b, change origin and move one O
// to the next periodic image. The DFT file also shuffles the sites.
const transform=([x,y,z])=>[1-y,2+x,z+1];
const reference={cell:[[-5,4,0],[-5,0,0],[0,0,6]],
  symbols:['O','Ca','Mg','O'],xyz:[2,0,3,1].map(i=>transform(frame.xyz[i]))};
reference.xyz[0][1]+=4;
const before=JSON.stringify([frame,symbols,reference]);
const a=alignCrystal(frame,symbols,reference,0);
assert.ok(a);
assert.equal(JSON.stringify([frame,symbols,reference]),before);
assert.deepEqual(a.rawReference.symbols,symbols);
a.distances.forEach((d,i)=>{
  close(d,0);
  close(distance(frame.xyz[i],a.rawReference.xyz[i]),0);
  close(distance(a.frame.xyz[i],a.reference.xyz[i]),0);
});
""")

    def test_displacement_in_average_cell_and_raw_dft_scale(self):
        self.run_js(r"""
const symbols=['Li','F'];
const frame={cell:cube(4),xyz:[[.98*4,0,0],[1,1,1]]};
const ref={cell:cube(4.4),xyz:[[.02*4.4,0,0],[1.1,1.1,1.1]],symbols};
// 4% shift across a periodic boundary becomes ±2% after centering.
const a=alignCrystal(frame,symbols,ref,.02*Math.cbrt(2));
assert.ok(a);
close(a.rawReference.cell[0][0],4.4);
close(a.rawReference.xyz[0][0],4.4);
close(a.frame.cell[0][0],4.2);
a.distances.forEach((d,i)=>{
  close(d,.02*4.2);
  close(distance(a.frame.xyz[i],a.reference.xyz[i]),d);
});
""")

    def test_unverified_or_incompatible_pairs_stay_unavailable(self):
        self.run_js(r"""
const symbols=['Li','F','F'];
const frame={cell:cube(4),xyz:[[0,0,0],[1,2,3],[3,1,2]]};
const ref={...frame,symbols};
for (const rms of [null,undefined,NaN,-1,.1]) {
  assert.equal(alignCrystal(frame,symbols,ref,rms),null);
}
for (const invalid of [null, {...ref,cell:cube(0)}, {...ref,symbols:['Li','Li','F']},
                       {...ref,xyz:frame.xyz.slice(1)}, {...ref,xyz:[[NaN,1,2],...frame.xyz.slice(1)]}]) {
  assert.equal(alignCrystal(frame,symbols,invalid,0),null);
}
""")
