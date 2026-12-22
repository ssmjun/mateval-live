// Static reports generate commands only. Studio reads a server-side model registry.
'use strict';
let importing=false, busyLaunch=false, readCount=0, observedFiles='', lastHistory='', lostWeight=false;
const selectedTasks=()=>Array.from($('taskSet').querySelectorAll('input:checked:not(:disabled)')).map(b=>b.value);
function currentModel(){return config?.models.find(m=>m.id===$('model')?.value)}
const scopeNames={full:'WBM 전체',sample:'WBM 표본',preview:'산화물 예제'};
const benchmarkLabel = m => m.suites.length>1?'두 벤치마크':m.suites[0]==='discovery'?'Discovery 전용':'Matbench 전용';
const friendly = m => ({chgnet_probe:'CHGNet',chgnet:'CHGNet 0.3.0',composition:'원소 임베딩',our_model:'사용자 모듈 예제'})[m?.id]||m?.label||'';
const modelTitle = m => friendly(m)+(m.preset&&studio&&!m.installed?' · 설치 필요':'');
function historyLabel(r){
  const m=config.models.find(m=>m.id===r.model);
  const title=r.checkpoint==='chgnet-0.3.0.safetensors'?'CHGNet 0.3.0':r.checkpoint||friendly(m)||r.model;
  const parts=[];
  if(r.limit)parts.push((scopeNames[r.wbm_scope]||'WBM')+' '+number(r.limit)+'개');
  if(r.tasks?.length)parts.push(r.tasks.length===1?(labels[r.tasks[0].replace(/^matbench_/,'')]||r.tasks[0]):'Matbench '+r.tasks.length+'과제');
  const date=r.id.replace(/^(\d{4})(\d\d)(\d\d)-(\d\d)(\d\d)(\d\d)-.*$/,'$1.$2.$3  $4:$5:$6');
  return {title,description:parts.join(' · '),date};
}
function updateStudio(){
  if(!config||!$('model'))return;
  if(!studio){fields();return}
  const runs=config.runs||[], history=JSON.stringify(runs);
  if(history!==lastHistory){
    $('runsTotal').textContent=number(runs.length);
    $('myRuns').innerHTML=runs.map(r=>{
      const {title,description,date}=historyLabel(r);
      const status=({running:'실행 중',complete:'완료',failed:'오류',interrupted:'중단'})[r.status]||r.status;
      return `<div class="recentItem"><button data-run="${esc(r.id)}" title="${esc(r.id)}">
        <div class="line"><b>${esc(title)}</b>${pill(status,r.status==='complete'?'':r.status==='failed'?'warn':'neutral')}</div>
        <p>${esc(description)}</p><small>${esc(date)} · ${formatTime(r.elapsed,true)}</small>
        <strong>결과 열기 ↗</strong></button>
        ${r.status!=='running'?'<button class="deleteRun" data-delete="'+esc(r.id)+'" aria-label="'+esc(date)+' 실행 기록 삭제">삭제</button>':''}</div>`;
    }).join('')||'<p class="muted emptyHistory">아직 실행한 실험이 없습니다.</p>';
    lastHistory=history;
  }
  scanOptions(false);fields();
}
function historySetup(){
  $('reload').onclick=$('rescan').onclick=()=>getConfig();
  $('historyJump').onclick=()=>{
    $('recentRuns').scrollIntoView({behavior:'smooth',block:'center'});
    $('recentRuns').focus({preventScroll:true});
  };
  const dialog=$('removeDialog');
  $('myRuns').onclick=e=>{
    const id=e.target.closest('[data-delete]')?.dataset.delete;
    const row=config.runs.find(r=>r.id===id);
    if(!row||row.status==='running')return;
    const label=historyLabel(row);
    dialog.dataset.removeId=id;$('removeError').textContent='';
    $('removeName').textContent=[label.title,label.description,label.date].filter(Boolean).join(' · ');
    dialog.showModal();
  };
  $('keepRun').onclick=()=>dialog.close();
  $('removeRun').onclick=async()=>{
    const id=dialog.dataset.removeId;
    $('removeRun').disabled=true;
    try{
      const r=await callAPI('delete-run',{id});
      if(r.deleted!==id)throw Error('다시 확인해 주세요.');
      if(runID===id){runID='';pollNo++;jobs.clear();active=null;fetching=false;resetExplorer();updateStatus()}
      await getConfig();dialog.close();
    }catch(err){$('removeError').textContent=err.message}
    finally{$('removeRun').disabled=false}
  };
}
async function putWeight(file){
  if(!file||busyLaunch||importing)return;
  const status=$('dropStatus');
  status.className='bad';
  const family=file.name.endsWith('.json')?'composition':file.name.endsWith('.safetensors')?'chgnet_probe':'';
  const target=config.models.find(m=>m.id===family&&m.can_import&&!m.disabled_reason);
  if(!target){status.textContent='지원하는 CHGNet .safetensors 또는 원소 임베딩 .json 파일을 선택하세요.';return}
  const max=family==='composition'?1:8;
  if(!file.size||file.size>max*1048576){status.textContent='빈 파일은 사용할 수 없습니다. 최대 '+max+' MiB까지 지원합니다.';return}
  if(extra.demo){status.textContent='미리보기에서는 전송하지 않습니다. Studio에 연결하면 서버에서 검증 후 추가됩니다.';return}
  importing=true;fields();
  $('model').disabled=true;$('addWeight').disabled=true;
  try{
    status.className='';status.textContent='파일 전송 및 검증 중…';
    const qs=new URLSearchParams({model:family,name:file.name});
    const res=await fetch('upload-checkpoint?'+qs,{method:'POST',body:file,headers:{'Content-Type':'application/octet-stream','X-MatFM':'1'}});
    const entry=await res.json();
    if(!res.ok)throw Error(entry.error||'파일을 추가하지 못했습니다.');
    const cfg=await callAPI('config');++readCount;config=cfg;
    $('model').value=family;suiteOptions();$('checkpoint').value=entry.id;
    if($('checkpoint').value!==entry.id)throw Error('목록을 새로고침한 후 선택하세요.');
    lostWeight=false;status.textContent='✓ '+entry.name+' 추가 및 선택 완료';
  }catch(err){status.className='bad';status.textContent=err.message}
  finally{importing=false;$('model').disabled=false;$('addWeight').disabled=false;fields()}
}
function dropSetup(){
  const box=$('dropZone'), el=$('weightFile');
  box.onclick=()=>el.click();
  el.onchange=()=>{putWeight(el.files[0]);el.value=''};
  for(const name of ['dragenter','dragover'])box.addEventListener(name,e=>{e.preventDefault();box.classList.add('drag')});
  box.ondragleave=()=>box.classList.remove('drag');
  box.ondrop=e=>{
    e.preventDefault();box.classList.remove('drag');
    if(e.dataTransfer.files.length===1)putWeight(e.dataTransfer.files[0]);
    else $('dropStatus').textContent='파일을 하나씩 올려주세요.';
  };
}
function scanOptions(fresh){
  const m=currentModel();if(!m)return;
  const files=m.checkpoints||[],key=JSON.stringify([m.id,...files.map(x=>x.id)]);
  if(!fresh&&key===observedFiles)return;
  observedFiles=key;
  const old=fresh?'':$('checkpoint').value;
  $('weights').hidden=!m.requires_checkpoint;
  if(fresh){
    lostWeight=false;
    if(studio){
      $('remoteFile').hidden=!m.can_import;
      $('importBox').hidden=true;
      $('remoteFile').setAttribute('aria-expanded','false');
      $('sourceURL').value='';
      $('importStatus').textContent='';
      $('importHint').textContent='공개 파일만 지원합니다. '+(m.id==='composition'?'원소 임베딩 JSON · 최대 1 MiB':'CHGNet Safetensors · 최대 8 MiB')+' · GitHub 또는 Hugging Face';
    }
  }
  if(old&&!files.some(f=>f.id===old))lostWeight=true;
  $('checkpoint').innerHTML='<option value="">'+(files.length?'파일 선택':'호환되는 파일 없음')+'</option>'+
       files.map(f=>`<option value="${esc(f.id)}">${esc(f.name)}</option>`).join('');
  const stock=m.id==='chgnet_probe'&&files.find(f=>f.name==='chgnet-0.3.0.safetensors');
  if(!lostWeight&&old)$('checkpoint').value=old;
  else if(!lostWeight&&fresh&&stock)$('checkpoint').value=stock.id;
  else if(!lostWeight&&files.length===1)$('checkpoint').value=files[0].id;
  $('checkpoint').disabled=!files.length;
  $('fileCount').textContent=(studio&&!extra.demo?'서버 ':'예제 ')+files.length+'개';
}
function suiteOptions(){
  const m=currentModel();
  $('enableMB').disabled=!m.suites.includes('matbench');
  $('enableWBM').disabled=!m.suites.includes('discovery');
  $('enableWBM').checked=!$('enableWBM').disabled;
  $('enableMB').checked=$('enableWBM').disabled&&!$('enableMB').disabled;
  $('pickTasks').open=$('enableMB').checked;
  $('benchMB').textContent=$('enableMB').disabled?'지원하지 않음':(m.tasks||config.tasks).length+'개 과제 지원';
  $('modelTag').textContent=benchmarkLabel(m);
  $('selectedModel').textContent=friendly(m);
  $('device').innerHTML=(m.devices||['cpu']).map(s=>`<option value="${esc(s)}">${esc(s.toUpperCase())}</option>`).join('');
  $('device').disabled=m.devices?.length===1;
  const allowed=m.tasks??config.tasks;
  for(const b of $('taskSet').querySelectorAll('input')){
    b.disabled=!allowed.includes(b.value);
    b.checked=!b.disabled&&b.value==='matbench_steels';
  }
  if(!selectedTasks().length&&allowed.length)$('taskSet').querySelector('input:not(:disabled)').checked=true;
  scanOptions(true);fields();
}
function getPlan(){
  const m=currentModel(),mb=$('enableMB').checked,wbm=$('enableWBM').checked;
  const suite=mb&&wbm?'auto':mb?'matbench':'discovery', scope=wbm?$('wbmScope').value:'preview';
  const md=wbm&&$('timeMD').checked;
  const data={model:m.id,suite,tasks:mb?selectedTasks():[],device:$('device').value,
    wbm_scope:scope,limit:wbm?(scope==='full'?256963:+$('nWBM').value):1,steps:wbm?(scope==='preview'?+$('nSteps').value:500):1,md_steps:md?+$('nMD').value:0,dt_fs:md?+$('dtMD').value:1};
  if(m.requires_checkpoint)data.checkpoint=$('checkpoint').value;
  const valid=(n,max)=>Number.isInteger(n)&&n>=1&&n<=max;
  let msg='';
  if(!mb&&!wbm)msg='실행할 벤치마크를 선택하세요.';
  else if(m.disabled_reason)msg=m.disabled_reason;
  else if(studio&&m.preset&&!m.installed)msg='서버에 '+(m.preset==='mace'?'MACE':'MatterSim')+' 환경을 연결하세요.';
  else if(m.requires_checkpoint&&!data.checkpoint)msg=lostWeight?'선택한 파일이 변경되었습니다. 다시 선택하세요.':'체크포인트 파일을 선택하세요.';
  else if(mb&&!data.tasks.length)msg='Matbench 과제를 한 개 이상 선택하세요.';
  else if(!valid(data.limit,scope==='preview'?96:scope==='sample'?256962:256963))msg='표시된 범위 내에서 물질 수를 입력하세요.';
  else if(!valid(data.steps,10000))msg='평가 횟수를 확인하세요.';
  else if(md&&(!valid(data.md_steps,1000000)||!(data.dt_fs>0&&data.dt_fs<=10000)))msg='MD 스텝 수와 시간 간격을 확인하세요.';
  return {data,msg,mb,wbm,md};
}
function fields(){
  const m=currentModel();if(!m)return;
  const {data:d,msg,mb,wbm,md}=getPlan();
  const files=m.checkpoints||[], f=files.find(x=>x.id===d.checkpoint);
  const dir=m.id==='chgnet_probe'?'chgnet/':m.id==='composition'?'composition/':'';
  $('weightMeta').textContent=extra.demo?'예제 체크포인트':!studio?'설치 후 예제 생성 명령으로 준비할 수 있습니다.':
    f?[(f.size>=1048576?fixed(f.size/1048576,2)+' MiB':fixed(f.size/1024,1)+' KiB'),new Date(f.mtime*1000).toLocaleString('ko-KR')+' 수정','서버 파일'].join('  ·  '):
    '서버의 체크포인트 루트 아래 '+(dir||'등록된 하위 폴더')+'에 파일을 넣어 주세요. 5초마다 갱신됩니다.';
  $('pickTasks').hidden=!mb;$('pickCrystal').hidden=!wbm;$('mdValues').hidden=!md;
  $('mdLabel').innerHTML=md&&d.md_steps>0&&d.dt_fs>0?`셀별 측정 ${physical(d.md_steps*d.dt_fs)} · 예열 10스텝 제외`:'';
  $('nChosen').textContent=number(d.tasks.length)+' / '+(m.tasks?.length??config.tasks.length)+'개';
  const picked=d.tasks.map(k=>labels[k.replace(/^matbench_/,'')]||k);
  $('selectedNames').textContent=picked.length?(picked.slice(0,2).join(' · ')+(picked.length>2?' 외 '+(picked.length-2)+'개':'')):'평가할 과제를 선택하세요';
  $('addSDK').hidden=!(m.preset&&(!studio||!m.installed));
  $('sdkCmd').textContent=m.preset?'python -m pip install -e ".[all,'+m.preset+']"':'';
  const official=d.wbm_scope!=='preview',full=d.wbm_scope==='full';
  const unsupported=m.preset&&(!official||!['mace_mpa','mattersim_5m'].includes(m.id))||f?.name==='chgnet-r2scan.safetensors';
  $('benchWBM').textContent=$('enableWBM').disabled?'지원하지 않음':unsupported?'구조 최적화':'결정 안정성 · 구조 최적화';
  $('scopeHint').textContent=(official?(full?'전체 실행은 오래 걸립니다. 첫 실행 시 원자료를 받습니다.':'고정 시드로 무작위 추출합니다.'):'3D 경로를 확인하는 예제입니다.')+
    (unsupported?' 구조만 평가합니다.':full?' 에너지 기준을 확인한 모델만 안정성을 채점합니다.':' F1을 계산할 수 있으면 표본 내 참고 순위를 표시합니다.');
  $('rankSource').hidden=!full||unsupported;
  $('methodNote').textContent=official?'FIRE · 최대 500스텝 · '+(m.id==='mattersim_5m'?'0.02':'0.05')+' eV/Å에서 조기 종료':'초기 구조 포함 · 고정 횟수';
  $('modelTag').textContent=benchmarkLabel(m);
  $('selectedModel').textContent=(m.id==='chgnet_probe'&&f?.name==='chgnet-0.3.0.safetensors')?'CHGNet 0.3.0':friendly(m);
  const captions={
    chgnet_probe:'Discovery는 에너지·힘·응력을 직접 계산합니다. Matbench는 CHGNet 특징으로 과제별 예측기를 따로 학습합니다.',
    composition:'원소별 특징을 고정하고 과제와 폴드마다 새 예측기를 학습합니다. 입력은 원소 비율입니다.',
    both:'물성 예측은 ExtraTrees, 구조 최적화와 MD는 CHGNet을 사용합니다. 장치 선택은 CHGNet에 적용됩니다.',
    baseline:'원소별 원자 비율로 다섯 폴드에서 ExtraTrees를 각각 학습합니다.',
    chgnet:'내장 CHGNet 0.3.0 가중치로 구조를 최적화합니다.'
  };
  $('modelCaption').textContent=m.preset?'공개 가중치 · MIT   /   첫 실행 시 서버에 다운로드합니다.':captions[m.id]||'서버에 등록한 Python 모듈로 지원 과제를 평가합니다.';
  const plan=[];
  $('planModel').textContent=(f?.name||m.label).replace(/\.safetensors$|\.json$/,'');
  $('planDevice').textContent=d.device.toUpperCase();
  if(wbm)plan.push([scopeNames[d.wbm_scope],number(d.limit)+'개 · '+(official?'최대 500스텝':number(d.steps)+'회')]);
  if(mb)plan.push(['Matbench v0.1',number(d.tasks.length)+'개 과제 · '+number(d.tasks.length*5)+'개 폴드']);
  if(md)plan.push(['별도 MD 속도 측정','10 / 80원자 · 셀별 '+number(d.md_steps)+'스텝']);
  plan.push(['검산 및 저장','리포트 · 점수 · 실행 기록']);
  $('planList').innerHTML=plan.map(([a,b],i)=>`<li><span>${i+1}</span><div><b>${esc(a)}</b><small>${esc(b)}</small></div></li>`).join('');
  $('formHint').textContent=msg;
  const running=!!config.runs?.some(r=>r.status==='running');
  $('launch').disabled=!!msg||busyLaunch||importing||running;
  $('launch').textContent=studio?(running?'기존 작업 진행 중':busyLaunch?'시작하는 중…':extra.demo?'예제 결과 열기  →':full?'전체 256,963개 평가 시작 →':'평가 시작  →'):'실행 명령 복사';
  if(!studio){
    const args=['python -m matfm_live run --model',m.module||m.id,'--suite',d.suite];
    if(f)args.push('--checkpoint','checkpoints/'+dir+f.name);
    if(mb)args.push('--task',d.tasks.length===13?'all':d.tasks.join(','));
    if(wbm)args.push('--wbm-scope',d.wbm_scope,'--limit',d.limit,'--steps',d.steps);
    if(m.requires_checkpoint||wbm)args.push('--device',d.device);
    if(md)args.push('--md-steps',d.md_steps,'--dt-fs',d.dt_fs);
    $('commandText').textContent=msg?'—':args.join(' ');
  }
}
function setupScope(){
  const v=$('wbmScope').value,all=v==='full',preview=v==='preview';
  const limit=all?256963:preview?96:256962;
  $('nWBM').value=all?256963:preview?3:96;
  $('nWBM').max=limit;$('nWBM').min=all?256963:1;$('nWBM').readOnly=all;
  $('nSteps').value=preview?80:500;$('nSteps').readOnly=!preview;
  $('stepName').textContent=preview?'구조당 평가 횟수':'최대 최적화 스텝';
  $('countRange').textContent=all?'256,963개 전체 · 고정':'최소 1개 ~ 최대 '+number(limit)+'개';
  $('presets').innerHTML=(all?[]:preview?[3,12,48,96]:[1,96,1000,10000,256962]).map(x=>'<button data-count="'+x+'">'+number(x)+'</button>').join('');
}
function drawStudio(){
  const models=config.models;
  const first=models.find(m=>m.id==='chgnet_probe'&&!m.disabled_reason&&m.checkpoints?.some(f=>f.name==='chgnet-0.3.0.safetensors'))||
    models.find(m=>!m.disabled_reason&&m.checkpoints?.length)||models.find(m=>m.id==='chgnet')||models.find(m=>!m.disabled_reason);
  const section=(name,set)=>set.length?`<optgroup label="${name}">${set.map(m=>`<option value="${esc(m.id)}" ${m.disabled_reason||studio&&m.preset&&!m.installed?'disabled':''}>${esc(m.disabled_reason?friendly(m)+' · 미지원':modelTitle(m))}</option>`).join('')}</optgroup>`:'';
  const rest=models.filter(m=>m!==first&&m.id!=='both'&&!(first.id==='chgnet_probe'&&m.id==='chgnet'));
  const options=section('기본 모델',[first])+section('Matbench 전용',rest.filter(m=>m.suites.length===1&&m.suites.includes('matbench')))+
      section('Discovery 전용',rest.filter(m=>m.suites.length===1&&m.suites.includes('discovery')))+
      section('등록한 모델',rest.filter(m=>m.suites.length!==1));
  $('studio').innerHTML=`<div class="heading studioHead"><div><h1>${studio?'새 실험':'실행 설정'}</h1>
     <p class="muted">${extra.demo?'미리보기 · 예제 결과만 열립니다. 파일은 전송되지 않습니다.':studio?'모델과 평가할 벤치마크를 선택하세요.':'저장된 리포트에서 서버용 명령을 만들 수 있습니다.'}</p></div>
     ${studio?'<button class="btn" id="historyJump">↺ 이전 실행 보기 <b id="runsTotal"></b></button>':''}</div>
   <div class="launchGrid"><div>
   <section class="card pad setupCard">
   <div class="line"><h2>모델</h2><div class="fileTools">${studio?'<button class="jump" id="rescan">새로고침 ↻</button>':''}<button class="jump" id="changeModel" aria-expanded="false">다른 모델 보기 ▾</button></div></div>
   <div class="selectGrid"><div class="modelBox"><b id="selectedModel"></b><span class="pill" id="modelTag"></span>
   <select id="model" hidden aria-label="다른 모델 선택">${options}</select></div>
   <label>장치<select id="device"></select></label></div>
   <div id="weights"><div class="line"><label for="checkpoint">체크포인트</label><div class="fileTools"><span id="fileCount"></span>${studio?'<button id="remoteFile" aria-expanded="false" aria-controls="importBox" class="jump" hidden>＋ 링크로 추가</button>':''}</div></div>
    <select id="checkpoint"></select><small id="weightMeta"></small>
    ${studio?`<div id="importBox" hidden>
      <label for="sourceURL">공개 체크포인트 주소</label>
      <div class="fileTools"><input id="sourceURL" type="url" autocomplete="off" maxlength="2048" spellcheck="false" placeholder="https://…" aria-describedby="importHint">
      <button class="btn" id="addWeight">가져오기</button></div>
      <small id="importHint"></small><small>인증 정보나 비공개 링크는 입력하지 마세요.</small>
    </div><div role="status" id="importStatus"></div>`:''}</div>
   <p class="muted" id="modelCaption"></p>
    ${studio?`<input type="file" accept=".safetensors,.json" id="weightFile" hidden>
    <button type="button" id="dropZone"><b>＋ 체크포인트를 놓거나 파일 선택</b><small>CHGNet .safetensors · 8 MiB 이내　/　원소 임베딩 .json · 1 MiB 이내</small></button>
    <div role="status" id="dropStatus"></div>`:''}
   <div id="addSDK" hidden><code id="sdkCmd" class="setup"></code><small>MACE와 MatterSim을 함께 쓸 때는 각각 별도 가상환경에 설치하세요. 준비 후 Studio를 다시 시작하세요.</small></div>
   </section>
   <section class="card pad setupCard">
   <div class="line"><h2>평가 범위</h2><small>중복 선택 가능</small></div>
   <div id="chooseSuites"><label><input id="enableWBM" type="checkbox"><span>Matbench Discovery<small id="benchWBM"></small></span></label>
   <label><input id="enableMB" type="checkbox"><span>Matbench<small id="benchMB"></small></span></label></div>
   <details id="pickTasks"><summary><span>Matbench <small id="nChosen"></small></span><span id="selectedNames"></span></summary>
   <div class="line taskTools"><span class="muted">과제마다 공식 5개 폴드를 사용합니다.</span><button id="allTasks" class="jump">전체 선택 / 해제</button></div>
   <div id="taskSet">${config.tasks.map(k=>`<label><input type="checkbox" value="${esc(k)}"><span>${esc(labels[k.replace(/^matbench_/,'')]||k)}<small>${esc(k.replace(/^matbench_/,''))}</small></span></label>`).join('')}</div>
   <p class="muted">처음 실행할 때 데이터를 내려받습니다. 구조가 많은 과제는 오래 걸릴 수 있습니다.</p></details>
   <div id="pickCrystal"><div class="line"><h3>WBM 평가 범위</h3><select id="wbmScope" aria-label="WBM 평가 범위"><option value="full">전체 · 256,963개</option><option value="sample">일부 · 직접 지정</option><option value="preview">예제 · 산화물 1~96개</option></select></div>
    <div class="wbmInputs"><label>물질 수<input type="number" inputmode="numeric" id="nWBM"><small id="countRange"></small></label>
    <label><span id="stepName"></span><input type="number" min="1" max="10000" inputmode="numeric" id="nSteps"><small id="methodNote"></small></label></div>
    <div id="presets"></div>
    <p class="muted" id="scopeHint"></p>
    <p class="rankNote" id="rankSource" hidden>순위 기준 · <a href="https://matbench-discovery.materialsproject.org/?sort=-F1" target="_blank" rel="noopener noreferrer">공식 F1 표 ↗</a> · 고유 원형 215,488개 · 힘 예측 모델</p>
    <label class="flex"><input type="checkbox" id="timeMD"> MD 속도도 측정하기 <small>10원자 · 80원자</small></label>
    <div id="mdValues"><div class="inputs"><label>셀별 MD 스텝<input type="number" id="nMD" value="60" min="1"></label><label>Δt<input type="number" min="0.001" step="any" value="1" id="dtMD">fs</label></div><div class="muted" id="mdLabel"></div></div>
   </div></section>
   <details class="quickHelp"><summary>${studio?'내 체크포인트 연결하기':'서버에서 시작하기'}</summary>
    <p>설치 후 모델 계열별로 한 번만 로더를 등록하세요. 같은 폴더에 추가한 파일은 5초마다 확인합니다.</p>
    <code class="setup">python -m pip install -e ".[all]"<br>python start.py</code>
   </details></div>
   <aside><section class="card planPanel">
    <div class="planCover">
    <svg aria-hidden="true" viewBox="0 0 173 128" fill="none"><g stroke="#77cfbc" stroke-width=".9">
    <path d="M10 60 50 37 90 60 90 106 50 129 10 106Z M50 83 90 60M50 83 10 60M50 83v46M50 37V-9L90-32 130-9V37L90 60M50 37 90 14 130 37M90 14V-32 M90 60 130 37 170 60 170 106 130 129 90 106 M90 60 130 83 170 60M130 83v46"/></g><g fill="#a9edd8"><circle cx="50" cy="37" r="3"/><circle cx="90" cy="60" r="4"/><circle cx="90" cy="14" r="3"/><circle cx="130" cy="37" r="3"/><circle cx="130" cy="83" r="4"/><circle cx="90" cy="106" r="3"/><circle cx="50" cy="83" r="3"/></g></svg>
    <div>${studio?'실행 요약':'설정 미리보기'}<span id="planDevice"></span></div><strong id="planModel"></strong></div>
   <div class="pad"><ol id="planList"></ol>
   ${studio?'':'<code class="setup" id="commandText"></code>'}
   <div id="formHint" role="status"></div><div id="launchError" role="alert" class="bad"></div><button id="launch" class="btn primary"></button></div></section>
   ${studio?`<section class="card pad recent" id="recentRuns" tabindex="-1"><div class="line"><h2>이전 실행</h2><button class="jump" id="reload">새로고침</button></div><div id="myRuns"></div></section>
      <dialog id="removeDialog"><h2>실행 기록을 삭제할까요?</h2><p id="removeName"></p>
        <p>${extra.demo?'예제 목록에서만 사라집니다. 새로고침하면 복원됩니다.':'선택한 실행의 리포트와 결과 파일이 서버에서 삭제됩니다. 체크포인트는 유지됩니다. 이 작업은 되돌릴 수 없습니다.'}</p>
        <div id="removeError" class="bad" role="alert"></div><div class="flex"><button class="btn" autofocus id="keepRun">취소</button><button class="btn" id="removeRun">삭제</button></div></dialog>`:''}
   </aside></div>`;
  $('model').value=first.id;
  $('changeModel').onclick=()=>{
    const select=$('model');
    select.hidden=!select.hidden;
    $('changeModel').textContent=select.hidden?'다른 모델 보기 ▾':'목록 닫기 ▴';
    $('changeModel').setAttribute('aria-expanded',String(!select.hidden));
    if(!select.hidden)select.focus();
  };
  $('model').onchange=()=>{suiteOptions();$('launchError').textContent='';if(!$('model').hidden)$('changeModel').click()};
  $('enableMB').onchange=()=>{$('pickTasks').open=$('enableMB').checked;fields()};
  $('wbmScope').onchange=()=>{setupScope();fields()};
  $('presets').onclick=e=>{if(e.target.dataset.count){$('nWBM').value=e.target.dataset.count;fields()}};
  setupScope();
  $('studio').oninput=ev=>{
    if(ev.target.id==='model')return;
    if(ev.target.id==='checkpoint')lostWeight=false;
    $('launchError').textContent='';fields();
  };
  $('allTasks').onclick=()=>{
    const boxes=[...$('taskSet').querySelectorAll('input:not(:disabled)')];
    const on=!boxes.every(b=>b.checked);boxes.forEach(b=>b.checked=on);fields();
  };
  if(studio){
    historySetup();dropSetup();
    $('remoteFile').onclick=()=>{
      const open=$('importBox').hidden;
      $('importBox').hidden=!open;
      $('remoteFile').setAttribute('aria-expanded',String(open));
      $('importStatus').textContent='';
      if(open)$('sourceURL').focus();else $('sourceURL').value='';
    };
    $('sourceURL').onkeydown=e=>{
      if(e.key==='Enter'){e.preventDefault();$('addWeight').click()}
      else if(e.key==='Escape')$('remoteFile').click();
    };
    $('addWeight').onclick=async()=>{
      if(importing||busyLaunch||!currentModel()?.can_import)return;
      const url=$('sourceURL').value.trim(), model=currentModel().id, note=$('importStatus');
      const controls=['model','checkpoint','remoteFile','sourceURL','addWeight','rescan'];
      note.className='bad';
      if(extra.demo){note.textContent='미리보기에서는 다운로드하지 않습니다.';return}
      if(!url.startsWith('https://')){note.textContent='https://로 시작하는 공개 파일 링크를 입력하세요.';return}
      importing=true;
      controls.forEach(k=>$(k).disabled=true);
      note.className='';note.textContent='파일을 받아 호환성을 확인하고 있습니다…';fields();
      try{
        const file=await callAPI('import-checkpoint',{model,url});
        const updated=await callAPI('config');
        ++readCount;config=updated;
        scanOptions(true);
        if(!currentModel().checkpoints.some(f=>f.id===file.id))throw Error('목록을 새로고침해 추가한 파일을 선택하세요.');
        $('checkpoint').value=file.id;lostWeight=false;
        note.textContent='✓ '+file.name+' 선택 완료';
      }catch(e){
        note.className='bad';
        note.textContent=e.message;
      }finally{
        importing=false;
        controls.forEach(k=>$(k).disabled=false);
        $('checkpoint').disabled=!currentModel()?.checkpoints?.length;
        fields();
      }
    };
  }
  $('launch').onclick=async()=>{
    if(!studio){
      try{await navigator.clipboard.writeText($('commandText').textContent);$('launch').textContent='복사 완료'}
      catch(e){
        const range=document.createRange();range.selectNodeContents($('commandText'));
        const sel=window.getSelection();sel.removeAllRanges();sel.addRange(range);
        $('launch').textContent='선택된 명령을 Ctrl+C 또는 ⌘C로 복사하세요';
      }
      return;
    }
    const plan=getPlan();if(plan.msg||busyLaunch)return;
    busyLaunch=true;$('launchError').textContent='';fields();
    try{
      const ans=await callAPI('run',plan.data);openRun(ans.id);await getConfig();
    }catch(e){$('launchError').textContent=e.message;await getConfig()}
    finally{busyLaunch=false;fields()}
  };
  suiteOptions();updateStudio();
}
async function getConfig(){
  if(!studio)return;
  const seq=++readCount;
  try{
    const data=await callAPI('config');
    if(seq!==readCount)return;
    config=data;
    if(!$('model'))drawStudio();
    if(view==='studio')$('message').hidden=true;
    updateStudio();
  }catch(e){showAlert('서버에 연결할 수 없습니다. '+e.message)}
}
function configureOffline(){
  const tasks=Object.keys(labels).filter(k=>k!=='WBM').map(k=>'matbench_'+k);
  const files=names=>names.map(name=>({id:name,name}));
  const both=['matbench','discovery'],devices=['cpu','cuda'];
  config={tasks,models:[
    {id:'chgnet_probe',module:'examples.chgnet_probe',label:'CHGNet · 체크포인트',suites:both,devices,requires_checkpoint:true,checkpoints:files(['chgnet-0.3.0.safetensors','chgnet-r2scan.safetensors'])},
    {id:'mace_mpa',label:'MACE-MPA-0 · Medium',preset:'mace',suites:['discovery'],devices,module:'examples.mace_mpa'},
    {id:'mace_mp',label:'MACE-MP-0b3 · Medium',preset:'mace',suites:['discovery'],devices,module:'examples.mace_mp'},
    {id:'mattersim_1m',label:'MatterSim v1 · 1M',preset:'mattersim',suites:['discovery'],devices,module:'examples.mattersim_1m'},
    {id:'mattersim_5m',label:'MatterSim v1 · 5M',preset:'mattersim',suites:['discovery'],devices,module:'examples.mattersim_5m'},
    {id:'composition',module:'examples.composition_weights',label:'조성 기반 예제 · 체크포인트',suites:['matbench'],requires_checkpoint:true,checkpoints:files(['periodic-pca-3.json','periodic-pca-6.json'])},
    {id:'both',label:'ExtraTrees + CHGNet',suites:both,devices},
    {id:'baseline',label:'ExtraTrees',suites:['matbench']},
    {id:'chgnet',label:'CHGNet 0.3.0',suites:['discovery'],devices}
  ]};
  $('studioTab').hidden=false;$('studioTab').textContent='실행 설정';drawStudio();
}
setInterval(()=>{if(studio&&view==='studio'&&!document.hidden&&!busyLaunch&&!importing)getConfig()},5000);
