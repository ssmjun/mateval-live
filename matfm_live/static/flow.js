'use strict';
const phaseLabels={dataset:'공식 데이터 불러오는 중',verified:'시료와 데이터 분할 검증 완료',model:'모델 준비',predict:'테스트 시료 예측',relax:'구조 최적화 준비'};
function taskInput(j){
  if(isDiscovery(j))return 'WBM 초기 구조 → 모델 최적화 구조와 DFT 구조 비교';
  const t=mbTarget(j);
  if(!t)return taskName(j);
  return t.input+' → '+t.label+(t.label.includes(t.source)?'':' ('+mbReference(j)+')');
}
// Classification scores can include a default class for missing predictions.
// Only count crystals with a model prediction for direct DFT comparisons.
function stabilityComparisons(r){
  return r.status==='complete'&&r.energy_compatible?r.n-(r.metrics?.missing_preds||0):0;
}
function weightStamp(j,compact=false){
  const m=j.meta;
  if(!m.checkpoint)return esc(modelName(j));
  const digest=m.checkpoint_sha256||'';
  return `<b>${esc(m.checkpoint)}</b> ${esc((m.device||'').toUpperCase())} ${digest?'<code title="'+esc(digest)+'">SHA-256 '+esc(compact?digest.slice(0,12):digest)+'</code>':''}`;
}
function phaseCaption(j){
  const e=j.raw.at(-1);
  if(e.type==='features')return e.method+' 특징 추출 '+number(e.done)+' / '+number(e.n)+'개';
  if(e.stage==='dataset'&&e.verifying)return '데이터 파일 확인 중';
  if(e.stage==='dataset'&&Number.isFinite(e.received))return '다운로드 중 ('+fixed(e.received/1048576,1)+' MiB)';
  if(e.type==='phase')return (e.fold?'폴드 '+e.fold+' ':'')+(phaseLabels[e.stage]||e.stage)+(e.file?' ('+e.file+')':'');
  if(e.type==='fold')return '폴드 '+e.fold+' 평가 완료';
  if(e.type==='train')return '폴드 '+e.fold+' 학습 중 ('+number(e.ntrain)+'개)';
  if(e.type==='result')return e.id+' 최종 구조 채점';
  if(e.type==='crystal'&&!e.symbols?.length)return e.id+' 구조 최적화 중';
  if(e.type==='crystal'||e.type==='frame')return e.id+' 평가 '+(e.step||0)+' / '+frameBudget(j.task)+'회';
  return '실행 준비 중';
}
function taskFlow(j){
  const d=isDiscovery(j),t=j.task,r=reportOf(j),compared=stabilityComparisons(r);
  const g=j.raw.findLast(e=>e.type==='features'),err=j.raw.findLast(e=>e.type==='batch_error');
  const stages=d?[
    ['구조 준비','WBM '+number(t.total||0)+'개',!!t.total],
    ['구조 최적화와 힘 수렴 확인',t.protocol?'FIRE 최대 500스텝':'FIRE 구조당 '+(t.steps||0)+'회',j.crystals.length===t.total&&!!j.crystals.at(-1)?.result],
    ['DFT 구조와 비교','구조 일치도 (RMSD AUC)',!!j.summary],
    ['검산',ready(j)?(compared?'DFT와 안정성 판정 비교 '+number(compared)+'개':r.energy_compatible?'유효한 안정성 예측 없음':'안정성 미평가'):statusNames[r.status],ready(j)]
  ]:[
    ['공식 분할',t.n?number(t.n)+'개 시료':'데이터 확인',!!(g||j.trains.length||j.raw.some(x=>x.stage==='verified'))],
    [g?'고정 특징 추출':'입력 준비',g?g.method+' '+number(g.done)+'개':(j.task.model==='ExtraTrees'?'원소 비율':'모델별 전처리'),g?g.done===g.n:!!j.trains.length],
    ['폴드별 학습과 예측',(g?.head||t.model||'예측기')+' '+j.folds.length+'/5',j.folds.length===5],
    ['검산',ready(j)?(t.metric+' (5개 폴드 평균)'):statusNames[r.status],ready(j)]
  ];
  const cur=stages.findIndex(x=>!x[2]);
  const text=stages.map(([label,info,ok],i)=>`<div class="${ok?'past':i===cur?r.status==='running'?'doing':r.status==='queued'?'':'fault':''}"><span>${ok?'✓':i+1}</span><div><b>${esc(label)}</b><small>${esc(info)}</small></div></div>`).join('');
  const failed=['failed','invalid','partial','skipped'].includes(r.status);
  const location=err?'특징 추출에 실패한 시료 '+err.ids.join(', '):d&&j.crystals.length&&!j.crystals.at(-1).result?j.crystals.at(-1).id+' ('+j.crystals.at(-1).frames.length+'회 평가)':!d&&j.trains.length>j.folds.length?'폴드 '+j.trains.at(-1).fold:'';
  return `<section class="card route"><div class="line"><h3>${esc(taskInput(j))}</h3>
   <button class="jump" data-samples="${ix(j)}">물질별 진단 ↗</button></div>
   <div class="trail">${text}</div>
   <div class="stamp">${weightStamp(j,true)}${g?'&emsp;고정된 특징으로 별도 예측기를 학습한 결과입니다.':''}</div>
   ${failed?'<div class="bad">'+esc([location,r.reason||j.error||statusNames[r.status]].filter(Boolean).join('\u2003'))+'</div>':''}
   </section>`;
}
function runFlow(){
  const rows=items(),g=rows.find(j=>j.meta.checkpoint);
  if(!rows.length)return fetching?'<div class="card pad">체크포인트와 실행 환경을 확인하고 있습니다.</div>':'';
  const bad=rows.filter(j=>['failed','invalid','partial','skipped'].includes(reportOf(j).status));
  const links=rows.map((j,i)=>{
    const r=reportOf(j);
    const label=isDiscovery(j)?(stabilityComparisons(r)?'WBM 구조와 안정성':'WBM 구조 최적화'):taskName(j);
    return `<button class="unit ${r.status}" data-job="${i}" title="${esc(taskInput(j))}"><span>${i+1}</span> ${esc(label)} <small>${statusNames[r.status]}</small></button>`;
  }).join('');
  return `<section class="card pathBlock"><div class="line"><div>
    <div class="stamp">${g?weightStamp(g,true):'과제를 선택하면 입력 데이터와 평가 과정, 결과를 볼 수 있습니다.'}</div></div>
    <button class="btn" data-view="explorer">물질별 분석 ↗</button></div>
    <div class="pathSteps">${links}${extra.extended?Object.keys(discoveryLabels).map(key=>'<span class="unit">'+discoveryLabels[key]+' <small>'+discStatus(key)+'</small></span>').join(''):''}</div>
    ${bad.map(j=>'<div class="bad">'+esc(taskName(j)+' ('+(reportOf(j).reason||statusNames[reportOf(j).status])+')')+'</div>').join('')}</section>`;
}
function diagnosticLink(j){
  if(!ready(j)&&!(j.folds.length||j.crystals.some(c=>c.result)))return '—';
  if(reportOf(j).status==='invalid')return '—';
  const cl=kind(j)==='classification';
  const n=j.folds.length;
  if(!j.inspection||j.inspection.n!==n){
    let miss=0,max=-1,name='';
    for(const f of j.folds)for(const p of f.points){
      if(cl&&(p.pred>.5)!==!!p.y)miss++;
      if(Math.abs(p.pred-p.y)>max){max=Math.abs(p.pred-p.y);name=p.name}
    }
    j.inspection={n,miss,name};
  }
  return `<button class="jump bySample" data-samples="${ix(j)}"${cl?' data-outcome="wrongMB"':''}>${cl?'분류 불일치 '+number(j.inspection.miss)+'건':sub(j.inspection.name)} ↗</button>`;
}
function discoveryScope(j){
  const r=reportOf(j),compared=stabilityComparisons(r);
  const parts=[
   ['결정 안정성',compared?'DFT와 판정 비교 '+number(compared)+'개':r.energy_compatible?'유효한 예측 없음':'에너지 기준 미확인'],
   ['구조 최적화',r.symmetry?'DFT 구조와 대칭성 비교':'DFT 구조와 일치도 비교'],
   ['포논과 열전도도',discStatus('phonons')],['분자동역학',!extra.extended&&extra.md?'속도만 측정':discStatus('md')],['이원자 분자',discStatus('diatomics')]
  ];
  return `<div class="scopeGrid">${parts.map(([a,b])=>'<div>'+a+'<small>'+esc(b)+'</small></div>').join('')}</div>`;
}
