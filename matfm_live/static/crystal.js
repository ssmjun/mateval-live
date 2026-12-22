/* Orthographic view of one recorded ASE cell. Canvas size belongs to its parent.
   Glyph radii and colors are illustrative. Sticks show direct O–X contacts
   at 1.2–2.75 Å, not inferred bond orders or a periodic coordination count. */
function crystalViewer(canvas) {
  const ctx = canvas.getContext('2d');
  const dot = (a, b) => a[0]*b[0] + a[1]*b[1] + a[2]*b[2];
  const diff = (a, b) => a.map((x,i) => x - b[i]);
  const mix = (a, b, t) => a.map((x,i) => x*Math.cos(t) + b[i]*Math.sin(t));
  const radius = s => ({O: .49, Cr: .76, Yb: .82, Sb: .7}[s] || .68);
  let camera, frame, symbols, drag, raf = 0, disposed = false;
  const schedule = () => {
    if (!raf && !disposed) raf = requestAnimationFrame(render);
  };
  function reset() {
    const x = [.51773321,.04616483,.85429570], y = [-.85151567,-.06895803,.51977480];
    camera = [mix(x,y,-.34), mix(y,x,.34), [.08290587,-.99655085,.00360822]];
    schedule();
  }

  function sphere({x, y, r, s}) {
    const hex = crystalViewer.color(s);
    const rgb = [1,3,5].map(i => parseInt(hex.slice(i,i+2),16));
    const tone = (amount, base) => 'rgb('+rgb.map(v=>Math.round(v*(1-amount) + base*amount)).join(',')+')';
    const light = ctx.createRadialGradient(x-.34*r,y-.41*r,0,x-.16*r,y-.24*r,1.29*r);
    for (const [offset, color] of [
      [0,tone(.95,255)], [.095,tone(.56,255)], [.28,tone(.18,255)], [.45,hex],
      [.68,tone(.28,6)], [.87,tone(.68,6)], [.95,tone(.58,6)], [1,tone(.28,6)]
    ]) light.addColorStop(offset,color);
    ctx.fillStyle = light;
    ctx.beginPath();
    ctx.arc(x,y,r,0,2*Math.PI);
    ctx.shadowColor = 'rgba(0,6,23,.48)';
    ctx.shadowBlur = r*.23;
    ctx.shadowOffsetY = r*.18;
    ctx.fill();
    ctx.shadowBlur = ctx.shadowOffsetY = 0;
    ctx.strokeStyle = 'rgba(255,255,255,.24)';
    ctx.lineWidth = .75;
    ctx.stroke();
  }
  function line(a,b) {
    ctx.beginPath();
    ctx.moveTo(a.x,a.y);
    ctx.lineTo(b.x,b.y);
    ctx.stroke();
  }
  function render() {
    raf = 0;
    const w = canvas.clientWidth, h = canvas.clientHeight;
    if (!frame || !w || !h || disposed) return;
    const ratio = Math.min(3, window.devicePixelRatio || 1);
    if (canvas.width !== Math.round(w*ratio)) canvas.width = Math.round(w*ratio);
    if (canvas.height !== Math.round(h*ratio)) canvas.height = Math.round(h*ratio);
    ctx.setTransform(ratio,0,0,ratio,0,0);
    ctx.clearRect(0,0,w,h);

    // Preserve raw coordinates and camera orientation throughout a trajectory.
    const {cell,xyz} = frame;
    const vertices = [[0,0,0]];
    for (const v of cell) vertices.push(...vertices.map(p=>v.map((x,i)=>x+p[i])));
    const center = vertices[7].map(x=>x/2);
    function project(point, r=0, s='') {
      const q = diff(point,center);
      return {x:dot(camera[0],q), y:-dot(camera[1],q), z:dot(camera[2],q), r, s};
    }
    const corners = vertices.map(p=>project(p));
    const atoms = xyz.map((p,i)=>project(p,radius(symbols[i]),symbols[i]));
    const points = [...corners,...atoms];
    const extent = key => Math.max(...points.map(p=>Math.abs(p[key])+p.r),.1);
    const scale = .46*Math.min(w/extent('x'),h/extent('y'));
    for (const p of points) {
      p.x = w/2 + scale*p.x;
      p.y = h/2 + scale*p.y;
      p.r *= scale;
    }
    ctx.lineWidth = 1.2;
    corners.forEach((p,i)=>{
      for (const mask of [1,2,4]) {
        if (i & mask) continue;
        const q = corners[i|mask];
        const back = (p.z+q.z) < 0;
        ctx.strokeStyle = back ? 'rgba(165,201,235,.39)' : 'rgba(173,211,242,.68)';
        ctx.setLineDash(back ? [4,4] : []);
        line(p,q);
      }
      ctx.fillStyle = 'rgba(174,215,246,.85)';
      ctx.beginPath();
      ctx.arc(p.x,p.y,2.1,0,2*Math.PI);
      ctx.fill();
    });
    ctx.setLineDash([]);
    // Contacts are drawn behind atoms. No synthetic periodic copies.
    const contacts = [];
    atoms.forEach((p,i)=>{
      if (p.s!=='O') return;
      atoms.forEach((q,j)=>{
        if (q.s==='O') return;
        const d = Math.hypot(...diff(xyz[i],xyz[j]));
        if (d>=1.2 && d<=2.75) contacts.push({p,q,z:p.z+q.z});
      });
    });
    for (const {p,q} of contacts.sort((a,b)=>a.z-b.z)) {
      const theta = Math.atan2(q.y-p.y,q.x-p.x);
      const r = .108*scale, dx = -r*Math.sin(theta), dy = r*Math.cos(theta);
      const gradient = ctx.createLinearGradient(p.x-dx,p.y-dy,p.x+dx,p.y+dy);
      gradient.addColorStop(0,'#59738e');
      gradient.addColorStop(.37,'#d7e2ee');
      gradient.addColorStop(1,'#50667d');
      ctx.lineWidth = r*2;
      ctx.strokeStyle = gradient;
      line(p,q);
    }
    atoms.sort((a,b)=>a.z-b.z).forEach(sphere);
  }

  const ac = new AbortController();
  const on = (name, callback) => canvas.addEventListener(name,callback,{signal:ac.signal});
  const {cursor, touchAction} = canvas.style;
  canvas.style.touchAction = 'none';
  canvas.style.cursor = 'grab';
  on('pointerdown', ev=>{
    if (drag || ev.button !== 0) return;
    canvas.setPointerCapture(ev.pointerId);
    drag = ev;
    canvas.style.cursor = 'grabbing';
  });
  on('pointermove', ev=>{
    if (!drag || drag.pointerId !== ev.pointerId) return;
    const dx = (ev.clientX-drag.clientX)*.012, dy = (ev.clientY-drag.clientY)*.012;
    const [x,y,z] = camera, z1 = mix(z,x,-dx);
    camera = [mix(x,z,dx),mix(y,z1,-dy),mix(z1,y,dy)];
    drag = ev;
    schedule();
  });
  on('lostpointercapture', ()=>{drag=null; canvas.style.cursor='grab';});
  on('dblclick',reset);
  const observer = new ResizeObserver(schedule);
  observer.observe(canvas);
  reset();
  return {
    draw(data, elements) { frame=data; symbols=elements || data.symbols; schedule(); },
    reset,
    destroy() {
      disposed=true;
      cancelAnimationFrame(raf);
      observer.disconnect();
      ac.abort();
      canvas.style.cursor=cursor;
      canvas.style.touchAction=touchAction;
    }
  };
}

crystalViewer.color = symbol => {
  const colors = {
    O:'#ff746f', Yb:'#82c5ff', Cr:'#53dfb7', Sb:'#ffd073', Fe:'#ffae6b',
    Mn:'#c59dfa', V:'#74cdec', Co:'#649dff', Ti:'#90daba', Al:'#bec6dc',
    Zn:'#f8bde0', Mg:'#adce64', Sc:'#f2cd86', Zr:'#a5d8ff'
  };
  return colors[symbol] || ['#9dd8ff','#baa7ff','#f1c797','#b7e6d9','#efd4ef'][
    [...String(symbol)].reduce((n,c)=>n+c.charCodeAt(0),0)%5
  ];
};
