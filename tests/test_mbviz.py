"""The interactive Matbench filters apply only to the visible fold's test samples."""
from pathlib import Path
import shutil
import subprocess
import unittest

from matfm_live.record import page

STATIC = Path(__file__).resolve().parents[1] / "matfm_live" / "static"


class MatbenchVisualization(unittest.TestCase):
    def test_offline_and_live_include_filter_panel(self):
        for live in (False, True):
            html = page([], live=live)
            self.assertIn("#mbGraph{", html)
            self.assertIn('id="mbBreakdown"', html)
            self.assertNotIn("%%mbviz.css%%", html)

    @unittest.skipUnless(shutil.which("node"), "Node.js is optional")
    def test_display_bins_classes_and_search(self):
        viewer = (STATIC / "viewer.js").read_text(encoding="utf8")
        detail = viewer[viewer.index("// Matbench: keep fold scores"):viewer.index("$('save').onclick")]
        checks = r"""
const assert=require('node:assert/strict');
const nodes={}, $=id=>nodes[id]??={}, fixed=(n,d)=>n.toFixed(d), esc=String, number=String;
let active={task:{task:'matbench_expt_is_metal',metric:'ROC AUC'}}, query='';
visiblePoints=[0,0,1,1,true].map((y,i)=>({
  id:'id'+i,name:'AB',fold:1,y,pred:[.5,.50001,.5,.50001,.3][i],err:.5
}));
const {counts}=mbGroups(visiblePoints,true);
assert.deepEqual(counts,{'00':1,'01':1,'10':2,'11':1,same:2,different:3});
mbFilter='different';fillRows();assert.equal($('size').textContent,'3개');
mbFilter='10';fillRows();assert.equal($('size').textContent,'2개');
query='ID4';fillRows();assert.equal($('size').textContent,'1개');
query='ID1';fillRows();assert.equal($('size').textContent,'0개');
const points=[-6,-2,-1,0,.4,1,5,6].map(pred=>({pred,y:0}));
const grouped=mbGroups(points,false);
assert.deepEqual(grouped.counts,{lower:3,equal:1,higher:4});
assert.deepEqual(grouped.bins,[1,0,0,0,1,1,1,2,0,0,0,1,1]);
assert.equal(mbGroups([{pred:5,y:5}],false).bins[6],1);
assert.equal(mbGroups([],false).limit,0);
"""
        subprocess.run(["node", "-"], input=(STATIC / "locale.js").read_text(encoding="utf8") + (STATIC / "targets.js").read_text(encoding="utf8")
                       + "\n" + detail + "\n" + checks, text=True, timeout=15, check=True)
