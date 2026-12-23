"""Test projected atom sizes using the actual canvas renderer."""
from pathlib import Path
import shutil
import subprocess
import unittest

STATIC = Path(__file__).resolve().parents[1] / "matfm_live" / "static"


CANVAS = r"""
const assert=require('node:assert/strict');
const window={devicePixelRatio:2},listeners={},circles=[];
let render;
let requestAnimationFrame=fn=>{render=fn;return 1},cancelAnimationFrame=()=>{};
class ResizeObserver {observe(){} disconnect(){}}
const gradient=()=>({addColorStop(){}});
const ctx={
  setTransform(){},clearRect(){circles.length=0},beginPath(){},stroke(){},fill(){},
  moveTo(){},lineTo(){},setLineDash(){},createRadialGradient:gradient,createLinearGradient:gradient,
  arc(x,y,r){
    assert.ok(x-r>=0&&x+r<=canvas.clientWidth&&y-r>=0&&y+r<=canvas.clientHeight);
    circles.push(r);
  }
};
const canvas={style:{},getContext:()=>ctx,clientWidth:480,clientHeight:256,
  addEventListener:(key,f)=>listeners[key]=f,setPointerCapture(){}};
const viewer=crystalViewer(canvas);
const symbols=['O','Yb'];
const frame=n=>({cell:[[n,0,0],[1,n,0],[0,0,n]],xyz:[[0,0,0],[n,n,n]]});
"""


@unittest.skipUnless(shutil.which("node"), "Node.js is optional")
class CrystalScaleTests(unittest.TestCase):
    def check_renderer(self, code):
        script = (STATIC / "crystal.js").read_text(encoding="utf8") + CANVAS + code
        subprocess.run(["node", "-"], input=script, text=True, check=True, timeout=10)

    def test_paired_drag_reset_selection_and_detach(self):
        self.check_renderer(r"""
viewer.destroy();
const group={}, pending=new Set();
requestAnimationFrame=f=>{pending.add(f);return f};
cancelAnimationFrame=f=>pending.delete(f);
function flush(n){
  assert.equal(pending.size,n);
  for(const f of pending)f();
  pending.clear();
}
const model={...frame(5),xyz:[[1,1,1],[3,1,1]]};
const dft={...frame(5),xyz:[[1,1,1],[2,2,1]]};
const material={symbols,frames:[model,dft],result:{}};
function pane(data){
  const events={},dots=[];
  let contacts=0;
  const context={...ctx,clearRect(){dots.length=0;contacts=0},
    arc(x,y,r){dots.push([x,y,r])},
    createLinearGradient(){contacts++;return gradient()}};
  const view=crystalViewer({...canvas,style:{},getContext:()=>context,
    addEventListener:(key,fn)=>events[key]=fn},group);
  view.draw(data,symbols,material,{highlight:0});
  return {view,events,dots,contacts:()=>contacts};
}
const left=pane(model),right=pane(dft);
function compare(){
  assert.deepEqual(left.dots.slice(0,8),right.dots.slice(0,8));
  assert.deepEqual(left.dots.at(-1),right.dots.at(-1));
  for(const p of [left,right]){
    assert.equal(p.contacts(),1);
    assert.equal(p.dots.length,11);
    const [x,y,r]=p.dots.at(-1);
    assert.ok(p.dots.slice(8,10).some(([u,v,s])=>u===x&&v===y&&r===s+3));
  }
}
function drag(p){
  p.events.pointerdown({button:0,pointerId:1,clientX:0,clientY:0});
  p.events.pointermove({pointerId:1,clientX:48,clientY:29});
  p.events.lostpointercapture();
}
flush(2);compare();
const initial=left.dots[0];
drag(left);flush(2);compare();
assert.notDeepEqual(left.dots[0],initial);
const rotated=left.dots[0];
drag(right);flush(2);compare();
assert.notDeepEqual(left.dots[0],rotated);
right.events.dblclick();flush(2);compare();
assert.deepEqual(left.dots[0],initial);
drag(left);right.view.destroy();flush(1);
assert.deepEqual(right.dots[0],initial);
const replacement=pane(dft);
flush(1);
assert.deepEqual(replacement.dots[0],left.dots[0]);
left.view.reset();flush(2);
assert.deepEqual(replacement.dots[0],initial);
left.view.destroy();
drag(replacement);flush(1);
replacement.view.destroy();
assert.equal(group.redraws.size,0);
""")

    def test_shared_scale_across_model_frames_dft_and_rotation(self):
        self.check_renderer(r"""
const start=frame(4),end=frame(6),reference={...frame(8),symbols};
reference.xyz[0][0]=-2;
const c={symbols,frames:[start,end],result:{reference}};
function radii(){
  render();
  return circles.slice(8).sort((a,b)=>a-b);
}
viewer.draw(start,symbols,c);
const initial=radii();
assert.equal(initial.length,2);
assert.ok(initial[0]<initial[1]);
viewer.draw(end,symbols,c);
assert.deepEqual(radii(),initial);
viewer.draw(reference,symbols,c);
assert.deepEqual(radii(),initial);
listeners.pointerdown({pointerId:1,button:0,clientX:0,clientY:0});
for(let i=1;i<=40;i++){
  listeners.pointermove({pointerId:1,clientX:12*i,clientY:19*i});
  assert.deepEqual(radii(),initial);
}
viewer.reset();
assert.deepEqual(radii(),initial);
// Paired model comparisons can pass frames with their own element lists.
const pair={frames:[{...start,symbols},reference]};
viewer.draw(pair.frames[0],symbols,pair);
assert.deepEqual(radii(),initial);
viewer.draw(reference,symbols,pair);
assert.deepEqual(radii(),initial);
// A new live run starts at its own scale. New frames and late DFT data
// must fit, without rescanning older frames each time.
const live={symbols,frames:[frame(4)]};
viewer.draw(live.frames[0],symbols,live);
const first=radii();
assert.ok(first[0]>initial[0]);
Object.defineProperty(live.frames[0],'xyz',{get(){throw Error('rescanned old frame')}});
live.frames.push(frame(4.01));
viewer.draw(live.frames[1],symbols,live);
assert.deepEqual(radii(),first);
live.result={reference};
viewer.draw(reference,symbols,live);
assert.deepEqual(radii(),initial);
viewer.draw(live.frames[1],symbols,live);
assert.deepEqual(radii(),initial);
viewer.draw(reference);
assert.deepEqual(radii(),initial);
viewer.destroy();
""")

    def test_overlay_pairs_survive_rotation_overlap_and_mode_change(self):
        self.check_renderer(r"""
const model={...frame(5),xyz:[[1,1,1],[3,1,1]]};
const dft={...frame(5),xyz:[[1,1,1],[3,3,1]]};
const pair={frames:[model,dft],symbols,result:{}};
const overlay={xyz:dft.xyz,highlight:0};
let path,contacts=0;
const strokes=[],arc=ctx.arc;
ctx.beginPath=()=>path={};
ctx.arc=(x,y,r)=>{arc(x,y,r);path={x,y,r}};
ctx.moveTo=(x,y)=>path.from=[x,y];
ctx.lineTo=(x,y)=>path.to=[x,y];
ctx.stroke=()=>strokes.push({...path,color:ctx.strokeStyle});
ctx.createLinearGradient=()=>{contacts++;return gradient()};
viewer.draw(model,symbols,pair);
render();
assert.equal(contacts,1);
const original=circles.slice(8).sort((a,b)=>a-b);
viewer.draw(model,symbols,pair,overlay);
listeners.pointerdown({pointerId:1,button:0,clientX:0,clientY:0});
for(let i=0;i<20;i++){
  if(i===10){overlay.highlight=1;viewer.draw(model,symbols,pair,overlay)}
  listeners.pointermove({pointerId:1,clientX:16*i,clientY:24*i});
  strokes.length=0;
  render();
  const rings=strokes.filter(s=>s.color==='#57E8FF');
  const selected=strokes.filter(s=>s.color==='#FFB14A');
  const spheres=strokes.filter(s=>s.color==='rgba(255,255,255,.24)').map(s=>s.r).sort((a,b)=>a-b);
  assert.equal(contacts,1);
  assert.equal(rings.length,2);
  assert.equal(selected.length,3);
  assert.deepEqual(spheres,original.map(r=>r*.52));
  const [line,a,b]=selected;
  assert.deepEqual(line.from,[a.x,a.y]);
  assert.deepEqual(line.to,[b.x,b.y]);
  assert.deepEqual(line.to,[rings[1].x,rings[1].y]);
  assert.equal(strokes.at(-1),b);
  assert.ok(a.r<rings[1].r&&rings[1].r<b.r);
  if(i<10)assert.deepEqual(line.from,line.to);
  else assert.notDeepEqual(line.from,line.to);
}
strokes.length=0;
viewer.draw(model,symbols,pair);
render();
assert.equal(contacts,2);
assert.deepEqual(circles.slice(8).sort((a,b)=>a-b),original);
assert.ok(!strokes.some(s=>s.color==='#57E8FF'||s.color==='#FFB14A'));
viewer.destroy();
""")
