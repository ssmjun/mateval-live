// Only the active WBM job contributes. A new job gets a new append-only journal.
'use strict';
const forecastCache = new WeakMap();
function forecastSummary(j,goal){
  const total=j?.task?.total;
  if(j?.task?.task!=='WBM'||j.summary||j.error||j.skip||
     !Number.isInteger(total)||total<1||!j.crystals?.length)return null;
  let s=forecastCache.get(j);
  if(!s){
    s={done:0,ids:new Set(),sums:[0],failed:0,outliers:0,invalid:0,unrelaxed:0};
    forecastCache.set(j,s);
  }
  // Include only final results, never the optimizer's intermediate frames.
  while(j.crystals[s.done]?.result){
    const c=j.crystals[s.done++],r=c.result;
    if(!c.id||r.id!==c.id||s.ids.has(c.id))s.badIds=true;
    s.ids.add(c.id);
    s.unrelaxed=r.converged===false?s.unrelaxed+1:0;
    if(r.failure){s.failed++;continue}
    if(r.excluded){s.outliers++;continue}
    const scored=c.energy_convention==='mp2020'||
      (c.energy_convention==='mp_raw'&&j.task.scope!=='preview');
    if([r.energy,r.fmax].some(x=>x!=null&&!Number.isFinite(x))){s.invalid++;continue}
    if(!scored)continue;
    if(!Number.isFinite(r.hull)||!Number.isFinite(r.target)){s.invalid++;continue}
    const error=Math.abs(r.hull-r.target);
    if(!Number.isFinite(s.sums.at(-1)+error)){s.invalid++;continue}
    // 5 eV/atom is the full WBM outlier threshold. Preview still scores these.
    if(error>5000)s.outliers++;
    s.sums.push(s.sums.at(-1)+error);
  }
  if(s.done>=total)return null;
  if(s.badIds)return {summary:'',detail:'',warning:tr('물질 ID가 중복되거나 일치하지 않아 MAE를 추정할 수 없어요.','Estimate unavailable due to duplicate or mismatched material IDs.')};
  const warning=[
    s.failed&&tr('계산 실패 '+s.failed+'개','Failed calculations: '+s.failed),
    s.outliers&&tr('에너지 이상치 '+s.outliers+'개','Energy outliers: '+s.outliers),
    s.invalid&&tr('수치 오류 '+s.invalid+'개','Numerical errors: '+s.invalid),
    s.unrelaxed>=5&&tr('최근 '+s.unrelaxed+'개 연속 힘 미수렴','Forces did not converge for the last '+s.unrelaxed+' materials')
  ].filter(Boolean).join(', ');

  // WBM order is not randomized. Project each consecutive block's average
  // onto the remaining rows instead of claiming a statistical confidence level.
  const n=s.sums.length-1,sum=s.sums[n],remaining=total-s.done;
  if(n<30||s.invalid)return warning?{summary:'',detail:'',warning}:null;
  const current=sum/n,blocks=Math.min(12,Math.floor(n/10)),scenarios=[];
  let start=0;
  for(let i=1;i<=blocks;i++){
    const end=Math.floor(n*i/blocks);
    const mean=(s.sums[end]-s.sums[start])/(end-start);
    scenarios.push(current+(mean-current)*(remaining/(n+remaining)));
    start=end;
  }
  const summary=tr('예상 MAE ','Estimated MAE ')+current.toFixed(1)+' meV/atom';
  const low=Math.min(...scenarios).toFixed(1),high=Math.max(...scenarios).toFixed(1);
  const range=low===high?low:low+tr('~','–')+high;
  const count=n.toLocaleString('en-US');
  let detail=tr('지금까지의 평균 오차예요(유효 '+count+'개). 평가 순서에 따라 '+blocks+
    '개 구간으로 나눴어요. 구간별 평균 오차를 남은 물질에 적용하면 최종 MAE는 '+range+' meV/atom이에요.',
    'Mean of '+count+' valid predictions. If the remaining materials match the mean error in any of the '+
    blocks+' consecutive groups, the final MAE would be '+range+' meV/atom.');
  if(Number.isFinite(goal)&&goal>=0){
    const hits=scenarios.filter(x=>x<=goal).length;
    detail+=tr(' '+blocks+'가지 경우 중 '+hits+'가지에서 목표('+goal+' meV/atom 이하)를 달성해요.',
      ' The MAE meets the target of ≤ '+goal+' meV/atom in '+hits+' of '+blocks+' scenarios.');
  }
  return {summary,detail,warning};
}
