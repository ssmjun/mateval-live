/* Recover one possible correspondence from the recorded coordinates. A small
   bounded search cannot replace StructureMatcher. Only show a bijection that
   reproduces the saved normalized RMSD, never change the reported score. */
function alignCrystal(frame, symbols, reference, rms) {
  const n=symbols?.length;
  const triple=a=>Array.isArray(a)&&a.length===3&&a.every(Number.isFinite);
  const valid=f=>Array.isArray(f?.cell)&&f.cell.length===3&&f.cell.every(triple)&&
    Array.isArray(f.xyz)&&f.xyz.length===n&&f.xyz.every(triple);
  if (!Number.isFinite(rms)||rms<0||!Array.isArray(symbols)||!n||n>128||!valid(frame)||
      !valid(reference)||!Array.isArray(reference.symbols)||reference.symbols.length!==n) return null;
  if (!symbols.every(s=>typeof s==='string'&&s.length)) return null;
  // Try the least frequent element first to limit the number of origins.
  const choices=symbols.map(s=>reference.symbols.flatMap((t,j)=>s===t?[j]:[]));
  const anchor=choices.reduce((i,list,j)=>list.length<choices[i].length?j:i,0);
  if (!choices[anchor].length) return null;

  const dot=(a,b)=>a[0]*b[0]+a[1]*b[1]+a[2]*b[2];
  const cross=([x,y,z],[u,v,w])=>[y*w-z*v,z*u-x*w,x*v-y*u];
  const diff=(a,b)=>a.map((v,i)=>v-b[i]);
  const norm=a=>Math.sqrt(dot(a,a));
  const unit=a=>a.map(x=>x/norm(a));
  const det=([a,b,c])=>dot(a,cross(b,c));
  const cart=([x,y,z],[a,b,c])=>[0,1,2].map(i=>x*a[i]+y*b[i]+z*c[i]);
  function fractional(xyz,cell) {
    const reciprocal=cell.map((_,i)=>cross(cell[(i+1)%3],cell[(i+2)%3]));
    const volume=det(cell);
    return xyz.map(p=>reciprocal.map(v=>dot(v,p)/volume));
  }
  const A=frame.cell, B=reference.cell;
  if (Math.min(Math.abs(det(A)),Math.abs(det(B)))<1e-6) return null;
  const angles=m=>m.map((a,i)=>{
    const b=m[(i+1)%3];
    return Math.acos(dot(a,b)/(norm(a)*norm(b)));
  });
  // Build a common lattice by averaging lengths and angles, then align
  // both it and the unstrained DFT lattice to the original trajectory.
  function average(a,b) {
    const alpha=angles(a),beta=angles(b);
    if (!beta.every((v,i)=>Math.abs(v-alpha[i])<=5*Math.PI/180)) return null;
    const [l,m,n]=a.map((v,i)=>(norm(v)+norm(b[i]))/2);
    const [ab,bc,ca]=alpha.map((v,i)=>Math.cos((v+beta[i])/2));
    const sin=Math.sqrt(1-ab*ab), h=(bc-ab*ca)/sin;
    return [[l,0,0],[m*ab,m*sin,0],[n*ca,n*h,n*Math.sqrt(1-ca*ca-h*h)]];
  }
  function axes(cell) {
    const x=unit(cell[0]),z=unit(cross(cell[0],cell[1]));
    return [x,cross(z,x),z.map(v=>v*Math.sign(det(cell)))];
  }
  function orient(cell) {
    const from=axes(cell),to=axes(A);
    return cell.map(p=>cart(from.map(v=>dot(v,p)),to));
  }

  const vectors=[];
  for (let i=-1;i<=1;i++) for (let j=-1;j<=1;j++) for (let k=-1;k<=1;k++) vectors.push([i,j,k]);
  function nearest(p,cell,images) {
    const d=cart(p.map(x=>x-Math.round(x)),cell);
    let best=Infinity,vector;
    for (const a of images) {
      const x=d[0]-a[0],y=d[1]-a[1],z=d[2]-a[2],d2=x*x+y*y+z*z;
      if (d2<best) {vector=[x,y,z];best=d2}
    }
    return {d2:best,vector};
  }
  // Bound the number of atom-pair distances on the UI thread. If two atoms
  // need the same site, discard the alignment rather than reuse that site.
  const original=fractional(frame.xyz,A);
  let delta=Infinity, result=null, budget=30000;
  function compare(modelCell,dftCell) {
    const common=average(modelCell,dftCell);
    if (!common||!(det(common)>1e-6)) return;
    const model=fractional(frame.xyz,modelCell);
    const ref=fractional(reference.xyz,dftCell);
    const images=vectors.map(v=>cart(v,common));
    for (const start of choices[anchor]) {
      const shift=diff(ref[start],model[anchor]);
      const used=new Set(),moves=[];
      for (let i=0;i<n;i++) {
        let best=Infinity,index,vector;
        for (const j of choices[i]) {
          if (--budget<0) return;
          const d=nearest(diff(diff(ref[j],model[i]),shift),common,images);
          if (d.d2<best) {best=d.d2;index=j;vector=d.vector}
        }
        if (index==null||used.has(index)) break;
        used.add(index);
        moves.push(vector);
      }
      if (moves.length!==n) continue;
      const mean=shift.map((_,k)=>moves.reduce((t,v)=>t+v[k],0)/n);
      const displacement=moves.map(v=>diff(v,mean));
      const distances=displacement.map(norm);
      const recovered=Math.sqrt(distances.reduce((s,x)=>s+x*x,0)/n)*Math.cbrt(n/det(common));
      const error=Math.abs(rms-recovered);
      if (!(error<delta&&error<=2e-5)) continue;
      // Recheck the nearest images after translating both centroids. The
      // omitted images are at least 1.5 interplanar spacings away.
      const minSpacing=det(common)/Math.max(...common.map((v,i)=>norm(cross(v,common[(i+1)%3]))));
      const offsets=fractional(displacement,common);
      if (offsets.some((p,i)=>distances[i]>=1.5*minSpacing||
          nearest(p,common,images).d2+1e-9<distances[i]**2)) continue;
      delta=error;
      // Undo the basis change while preserving the closest periodic images.
      const back=fractional(A,modelCell);
      const cell=orient(back.map(v=>cart(v,common)));
      const dft=orient(back.map(v=>cart(v,dftCell)));
      const aligned=offsets.map((v,i)=>
        cart(v.map((x,k)=>x+model[i][k]),modelCell));
      const refFrac=fractional(aligned,A);
      result={frame:{cell,xyz:original.map(p=>cart(p,cell))},
              reference:{cell,xyz:refFrac.map(p=>cart(p,cell)),symbols},
              rawReference:{cell:dft,xyz:refFrac.map(p=>cart(p,dft)),symbols},distances};
    }
  }
  // Signed permutations and simple shears of the model basis. A determinant
  // of ±1 keeps the periodic lattice intact. Prefer the original cell first.
  const candidates=vectors.map(v=>({v,p:cart(v,A)}));
  const choicesByAxis=B.map((b,i)=>candidates.filter(({p})=>{
    const ratio=norm(p)/norm(b);
    return ratio>=1/1.2&&ratio<=1.2;
  }).sort((a,b)=>b.v[i]-a.v[i]||norm(a.v)-norm(b.v)));
  for (const a of choicesByAxis[0]) for (const b of choicesByAxis[1]) for (const c of choicesByAxis[2]) {
    if (Math.abs(det([a.v,b.v,c.v]))!==1) continue;
    compare([a.p,b.p,c.p],B);
    if (delta<1e-8||budget<=0) return result;
  }
  return result;
}
