'use strict';
const discoveryLabels={diatomics:'이원자 분자',md:'분자동역학',phonons:'포논과 열전도도'};
const discUnits={kappa_dft:'W/(m K)',kappa_model:'W/(m K)',pressure_gpa:'GPa',pressure_mae:'GPa',temperature_k:'K',curve_mae_ev:'eV',vdos_error:'%',adf_error:'%',rdf_error:'%',run_time_sec:'s'};
const discStates={complete:'완료',partial:'일부 완료',failed:'계산 실패',queued:'대기',running:'계산 중'};
function discStatus(key){
  return discStates[extra.extended?.tasks?.[key]?.status]||'미평가';
}
function discCard(key){
  const t=extra.extended.tasks[key]||{status:'queued'},m=t.metrics||{};
  const measure=(label,k,n=2)=>Number.isFinite(m[k])?
    `<small>${label}</small><div class="discMeasure">${fixed(m[k],n)} <span>${discUnits[k]||''}</span></div>`:'';
  const sub=(label,k,n=3)=>Number.isFinite(m[k])?`<small>${label} <b>${fixed(m[k],n)} ${discUnits[k]||''}</b></small>`:'';
  const values=key==='diatomics'?measure('PBE 대비 곡선 평균 절대 오차','curve_mae_ev',4):
    key==='phonons'?measure('모델 열전도도','kappa_model')+sub('DFT 기준','kappa_dft',2)+sub('대칭 상대 차이','kappa_srd',4)+sub('평균 절대 대칭 상대 차이','kappa_abs_srd',4):
    measure('CMDS','cmds',4)+measure('평균 온도','temperature_k')+sub('평균 압력','pressure_gpa')+
    sub('압력 평균 절대 오차','pressure_mae')+sub('진동 상태밀도 오차','vdos_error')+sub('방사 분포 오차','rdf_error')+sub('각도 분포 오차','adf_error');
  const count=t.total>1?number(t.n)+' / '+number(t.total)+'개':'';
  const foot=[count,Number.isFinite(t.elapsed_s)?formatTime(t.elapsed_s):''].filter(Boolean).join('  ');
  return `<article><header><b>${discoveryLabels[key]}</b><span class="${t.status==='complete'?'':'incomplete'}">${discStatus(key)}</span></header>
    ${values}${t.status==='running'?'<progress aria-label="계산 중"></progress>':''}
    <p>${esc(t.note||'')}</p>${foot?'<small>'+foot+'</small>':''}</article>`;
}
function discPanel(){
  if(!extra.extended)return '';
  const e=extra.extended;
  return `<section class="discMore"><h3>추가 과제${e.preview?' 예제':''}</h3>
    <div class="discCards">${Object.keys(discoveryLabels).map(discCard).join('')}</div>
    ${e.archived?'<p class="discNote">별도 CHGNet 예제에서 기록한 요약값입니다. 실행 시간과 구조 기록은 WBM에 해당합니다.</p>':''}</section>`;
}
function discStage(){
  const tasks=extra.extended?.tasks;
  if(!tasks)return null;
  const key=Object.keys(tasks).find(k=>tasks[k].status==='running');
  if(!key)return null;
  return {title:discoveryLabels[key],short:discoveryLabels[key],caption:tasks[key].note||'준비 중',
    done:Object.values(tasks).filter(t=>['complete','partial','failed'].includes(t.status)).length,
    total:3,unit:'개 추가 과제',time:now(),clock:'실험 경과'};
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
