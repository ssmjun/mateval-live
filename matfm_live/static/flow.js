'use strict';
let phaseLabels;
onLanguageChange(()=>{phaseLabels={dataset:tr('공식 데이터 불러오는 중','Loading official data'),verified:tr('시료와 데이터 분할 검증 완료','Samples and splits verified'),model:tr('모델 준비','Preparing model'),predict:tr('테스트 시료 예측','Predicting test samples'),relax:tr('구조 최적화 준비','Preparing relaxation')};});
function taskInput(j){
  if(isDiscovery(j))return tr('WBM 초기 구조 → 모델로 최적화 → DFT 구조와 비교','Initial WBM structures → relax with the model → compare with DFT');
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
  if(e.type==='features')return e.method+tr(' 특징 추출 ',' features extracted: ')+number(e.done)+' / '+number(e.n)+tr('개','');
  if(e.stage==='dataset'&&e.verifying)return tr('데이터 파일 확인 중','Checking data file');
  if(e.stage==='dataset'&&Number.isFinite(e.received))return tr('다운로드 중 (','Downloading (')+fixed(e.received/1048576,1)+' MiB)';
  if(e.type==='phase')return (e.fold?tr('폴드 ','Fold ')+e.fold+' ':'')+(phaseLabels[e.stage]||e.stage)+(e.file?' ('+e.file+')':'');
  if(e.type==='fold')return tr('폴드 ','Fold ')+e.fold+tr(' 평가 완료',' complete');
  if(e.type==='train')return tr('폴드 ','Fold ')+e.fold+tr(' 학습 중 (',' training (')+number(e.ntrain)+tr('개)',' samples)');
  if(e.type==='result')return tr(e.id+' 최종 구조 채점','Scoring the final structure for '+e.id);
  if(e.type==='crystal'&&!e.symbols?.length)return tr(e.id+' 구조 최적화 중','Relaxing the structure of '+e.id);
  if(e.type==='crystal'||e.type==='frame')return e.id+tr(' 평가 ',', evaluation ')+(e.step||0)+' / '+frameBudget(j.task)+tr('회','');
  return tr('실행 준비 중','Preparing run');
}
function taskFlow(j){
  const d=isDiscovery(j),t=j.task,r=reportOf(j);
  const g=d?null:j.raw.findLast(e=>e.type==='features'),err=d?null:j.raw.findLast(e=>e.type==='batch_error');
  const finished=ready(j),verified=tr('최종 점수 검증','Verify final scores');
  const tally=d?wbmTally(j):null;
  const n=t.total||r.n||0;
  // Relaxation and comparison run back to back for each material, not in two dataset passes.
  const stages=d?[
    [tr('모델과 데이터 준비','Prepare model and data'),n?'WBM '+number(n)+tr('개',' materials'):'',
     finished||!!j.summary||!!j.crystals.length||j.raw.at(-1)?.stage==='relax'],
    [tr('물질별 구조 최적화와 DFT 비교','Relax each structure and compare with DFT'),
     n?number(tally.done)+' / '+number(n)+tr('개 처리',' processed'):'',
     finished||!!j.summary||n>0&&tally.done===n],
    [verified,finished?tr('평가 기록과 점수 확인','Scores checked against run logs'):'',finished]
  ]:[
    [tr('공식 데이터 분할 확인','Check official splits'),t.n?number(t.n)+tr('개 시료',' samples'):'',finished||!!(g||j.trains.length||j.raw.some(x=>x.stage==='verified'))],
    [g?tr('특징 추출','Extract features'):tr('입력 준비','Prepare inputs'),g?g.method+' '+number(g.done)+tr('개',''):(t.model==='ExtraTrees'?tr('원소 비율','Atomic fractions'):tr('모델별 전처리','Model preprocessing')),finished||(g?g.done===g.n:!!j.trains.length)],
    [tr('폴드별 학습과 예측','Train and predict per fold'),(g?.head||t.model||tr('예측기','Predictor'))+' '+j.folds.length+'/5',finished||j.folds.length===5],
    [verified,finished?(t.metric+tr(' (5개 폴드 평균)',' (mean of five folds)')):'',finished]
  ];
  const cur=stages.findIndex(x=>!x[2]);
  const pending=['running','queued'].includes(r.status);
  const text=stages.map(([label,info,ok],i)=>{
    const current=i===cur;
    const state=ok?'complete':current?r.status:pending?'queued':'idle';
    const caption=state==='idle'?tr('미실행','Not run'):statusNames[state];
    const cls=ok?'past':state==='running'?'doing':current&&!pending?'fault':'';
    return `<div class="${cls}"${state==='running'?' aria-current="step"':''}><span>${esc(caption)}</span>
      <div><b>${esc(label)}</b>${info?'<small>'+esc(info)+'</small>':''}</div></div>`;
  }).join('');
  const failed=['failed','invalid','partial','skipped'].includes(r.status);
  const location=err?tr('특징 추출에 실패한 시료 ','Feature extraction failed for ')+err.ids.join(', '):d&&j.crystals.length&&!j.crystals.at(-1).result?j.crystals.at(-1).id+' ('+j.crystals.at(-1).frames.length+tr('회 평가)',' evaluations)'):!d&&j.trains.length>j.folds.length?tr('폴드 ','Fold ')+j.trains.at(-1).fold:'';
  return `<section class="card route"><div class="line"><h3>${d?tr('WBM 평가 진행 상황','WBM evaluation progress'):esc(taskInput(j))}</h3>
   <button class="jump" data-samples="${ix(j)}">${tr('물질별 분석','Materials')} ↗</button></div>
   <div class="trail">${text}</div>
   ${g?'<div class="stamp">'+tr('추출한 특징은 그대로 두고 예측기만 학습해요.','Only the predictor trains on the extracted features.')+'</div>':''}
   ${failed?'<div class="bad">'+esc([location,serverMessage(r.reason||j.error)||statusNames[r.status]].filter(Boolean).join('\u2003'))+'</div>':''}
   </section>`;
}
function runFlow(){
  const rows=items(),g=rows.find(j=>j.meta.checkpoint);
  if(!rows.length)return fetching?'<div class="card pad">'+tr('체크포인트와 실행 환경을 확인하고 있어요.','Checking the checkpoint and environment…')+'</div>':'';
  const bad=rows.filter(j=>['failed','invalid','partial','skipped'].includes(reportOf(j).status));
  const links=rows.map((j,i)=>{
    const r=reportOf(j);
    const task=label=>`<button class="unit ${r.status}" data-job="${i}" title="${esc(taskInput(j))}">${esc(label)} <small>${esc(statusNames[r.status])}</small></button>`;
    if(!isDiscovery(j))return task(taskName(j));
    const skipped=ready(j)?!stabilityComparisons(r):
      j.crystals.length>0&&j.crystals[0].energy_convention===null;
    const label=tr('결정 안정성','Crystal stability');
    const stability=skipped?`<span class="unit">${label} <small>${tr('미평가','Not evaluated')}</small></span>`:
      `<button class="unit ${r.status}" data-samples="${i}">${label} <small>${esc(statusNames[r.status])}</small></button>`;
    return task(tr('WBM 구조 최적화','WBM structure relaxation'))+stability;
  }).join('');
  return `<section class="card pathBlock"><div class="line"><div>
    <div class="stamp">${g?weightStamp(g,true):tr('과제를 선택해 입력 데이터와 평가 과정, 결과를 확인하세요.','Select a task to see inputs, evaluation steps and results.')}</div></div>
    <button class="btn" data-view="explorer">${tr('물질별 분석','Materials')} ↗</button></div>
    <div class="pathSteps">${links}${extra.extended?Object.keys(discoveryLabels).map(key=>'<span class="unit">'+discoveryLabels[key]+' <small>'+discStatus(key)+'</small></span>').join(''):''}</div>
    ${bad.map(j=>'<div class="bad">'+esc(taskName(j)+' ('+(serverMessage(reportOf(j).reason)||statusNames[reportOf(j).status])+')')+'</div>').join('')}</section>`;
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
  return `<button class="jump bySample" data-samples="${ix(j)}"${cl?' data-outcome="wrongMB"':''}>${cl?tr('분류 불일치 ','Misclassified: ')+number(j.inspection.miss)+tr('건',''):sub(j.inspection.name)} ↗</button>`;
}
function discoveryScope(j){
  const r=reportOf(j),compared=stabilityComparisons(r);
  const parts=[
   [tr('결정 안정성','Crystal stability'),compared?tr('DFT와 안정성 판정 비교 ','Decisions compared with DFT: ')+number(compared)+tr('개',''):r.energy_compatible?tr('유효한 예측 없음','No valid predictions'):tr('에너지 기준 미확인','Energy reference unverified')],
   [tr('구조 최적화','Structure relaxation'),r.symmetry?tr('DFT 구조와 대칭성 비교','Compare symmetry with DFT'):tr('DFT 구조와의 일치도','Compare structure with DFT')],
   [tr('포논과 열전도도','Phonons and thermal conductivity'),discStatus('phonons')],[tr('분자동역학','Molecular dynamics'),!extra.extended&&extra.md?tr('속도만 측정','Speed only'):discStatus('md')],[tr('이원자 분자','Diatomic molecules'),discStatus('diatomics')]
  ];
  return `<div class="scopeGrid">${parts.map(([a,b])=>'<div>'+a+'<small>'+esc(b)+'</small></div>').join('')}</div>`;
}
