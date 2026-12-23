'use strict';
let discoveryLabels,discStates;
onLanguageChange(()=>{
  discoveryLabels={diatomics:tr('이원자 분자','Diatomic molecules'),md:tr('분자동역학','Molecular dynamics'),phonons:tr('포논과 열전도도','Phonons and thermal conductivity')};
  discStates={complete:tr('완료','Complete'),partial:tr('일부 완료','Partial'),failed:tr('계산 실패','Failed'),queued:tr('대기','Queued'),running:tr('계산 중','Running')};
});
const discUnits={kappa_dft:'W/(m K)',kappa_model:'W/(m K)',pressure_gpa:'GPa',pressure_mae:'GPa',temperature_k:'K',curve_mae_ev:'eV',vdos_error:'%',adf_error:'%',rdf_error:'%',run_time_sec:'s'};
function discStatus(key){
  return discStates[extra.extended?.tasks?.[key]?.status]||tr('미평가','Not evaluated');
}
function discCard(key){
  const t=extra.extended.tasks[key]||{status:'queued'},m=t.metrics||{};
  const measure=(label,k,n=2)=>Number.isFinite(m[k])?
    `<div class="discMeasure"><span>${label}</span>${fixed(m[k],n)}${discUnits[k]?' <span>'+discUnits[k]+'</span>':''}</div>`:'';
  const sub=(label,k,n=3)=>Number.isFinite(m[k])?`<div class="discDetail">${label} <b>${fixed(m[k],n)} ${discUnits[k]||''}</b></div>`:'';
  const condition=Number.isFinite(m.cmds)?sub:measure;
  const values=key==='diatomics'?measure(tr('PBE 대비 곡선 평균 절대 오차','Curve MAE vs. PBE'),'curve_mae_ev',4):
    key==='phonons'?measure(tr('모델 열전도도','Predicted thermal conductivity'),'kappa_model')+
    measure(tr('DFT 열전도도','DFT thermal conductivity'),'kappa_dft')+
    sub(tr('대칭 상대 차이','Symmetric relative difference'),'kappa_srd',4)+sub(tr('평균 절대 대칭 상대 차이','Mean absolute symmetric relative difference'),'kappa_abs_srd',4):
    measure('CMDS','cmds',4)+condition(tr('평균 온도','Mean temperature'),'temperature_k',2)+condition(tr('평균 압력','Mean pressure'),'pressure_gpa',3)+
    sub(tr('압력 평균 절대 오차','Pressure MAE'),'pressure_mae')+sub(tr('진동 상태밀도 오차','Vibrational density of states error'),'vdos_error')+sub(tr('방사 분포 오차','Radial distribution error'),'rdf_error')+sub(tr('각도 분포 오차','Angular distribution error'),'adf_error');
  const count=t.total>1?number(t.n)+' / '+number(t.total)+tr('개',''):'';
  const foot=[count,Number.isFinite(t.elapsed_s)?formatTime(t.elapsed_s):''].filter(Boolean).join('  ');
  return `<article><header><b>${discoveryLabels[key]}</b><span class="${t.status==='complete'?'':'incomplete'}">${discStatus(key)}</span></header>
    ${values}${t.status==='running'?'<progress aria-label="'+tr('계산 중','Running')+'"></progress>':''}
    <p>${esc(serverMessage(t.note)||'')}</p>${foot?'<small>'+foot+'</small>':''}</article>`;
}
function discPanel(){
  if(!extra.extended)return '';
  const e=extra.extended;
  return `<section class="discMore"><h3>${e.preview?tr('추가 과제 예제','Additional task examples'):tr('추가 과제','Additional tasks')}</h3>
    <div class="discCards">${Object.keys(discoveryLabels).map(discCard).join('')}</div>
    ${e.archived?'<p class="discNote">'+tr('추가 과제는 별도의 CHGNet 예제 결과예요. 실행 시간과 구조는 WBM 기준이에요.','These summaries come from a separate CHGNet example. The runtime and structures are for WBM.')+'</p>':''}</section>`;
}
function discStage(){
  const tasks=extra.extended?.tasks;
  if(!tasks)return null;
  const key=Object.keys(tasks).find(k=>tasks[k].status==='running');
  if(!key)return null;
  return {title:discoveryLabels[key],short:discoveryLabels[key],caption:serverMessage(tasks[key].note)||tr('준비 중','Preparing'),
    done:Object.values(tasks).filter(t=>['complete','partial','failed'].includes(t.status)).length,
    total:3,unit:tr('개 추가 과제',' additional tasks'),time:now(),clock:tr('실험 경과','Elapsed')};
}
function discCSV(rows){
  const ext=extra.extended;
  if(!ext)return;
  const j=wbms()[0];if(!j)return;
  for(const [id,t] of Object.entries(ext.tasks)){
    const entries=Object.entries(t.metrics||{});
    for(const [key,value] of entries.length?entries:[['','']]){
      rows.push([j.key,modelName(j),id,t.status,ext.preview?'preview':'full',t.n,'all',key,value,'',discUnits[key]||'',t.elapsed_s,j.meta.checkpoint,j.meta.checkpoint_sha256]);
    }
  }
}
