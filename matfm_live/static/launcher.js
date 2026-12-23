// Static reports generate commands only. Studio reads a server-side model registry.
'use strict';
let importing=false, busyLaunch=false, readCount=0, observedFiles='', lastHistory='', lostWeight=false;
const selectedTasks=()=>Array.from($('taskSet').querySelectorAll('input:checked:not(:disabled)')).map(b=>b.value);
function currentModel(){return config?.models.find(m=>m.id===$('model')?.value)}
const scopeNames={full:'WBM 전체',sample:'WBM 표본',preview:'산화물 예제'};
const benchmarkLabel = m => m.suites.length>1?'두 벤치마크':m.suites[0]==='discovery'?'Discovery 전용':'Matbench 전용';
const friendly = m => ({chgnet_probe:'CHGNet',chgnet:'CHGNet 0.3.0',composition:'원소 임베딩',our_model:'사용자 모듈 예제'})[m?.id]||m?.label||'';
const modelTitle = m => friendly(m).replaceAll('\u00b7',' ')+(m.preset&&studio&&!m.installed?' (설치 필요)':'');
function historyLabel(r){
  const m=config.models.find(m=>m.id===r.model);
  const title=r.checkpoint==='chgnet-0.3.0.safetensors'?'CHGNet 0.3.0':r.checkpoint||friendly(m)||r.model;
  const parts=[];
  if(r.discovery_tasks==='all')parts.push('Discovery 전체 과제');
  if(r.limit)parts.push((scopeNames[r.wbm_scope]||'WBM')+' '+number(r.limit)+'개');
  if(r.tasks?.length)parts.push(r.tasks.length===1?(labels[r.tasks[0].replace(/^matbench_/,'')]||r.tasks[0]):'Matbench '+r.tasks.length+'과제');
  const stamp=runStamp(r.created);
  const legacy=/^(\d{8})-(\d\d)(\d\d)\d\d-[a-f0-9]{12}$/.exec(r.id);
  const date=stamp?stamp+' KST':legacy?legacy[1]+'_'+legacy[2]+'h'+legacy[3]+'m (서버 시각)':'';
  return {title,description:parts.join(', '),date};
}
function updateStudio(){
  if(!config||!$('model'))return;
  if(!studio){fields();return}
  const runs=config.runs||[], history=JSON.stringify(runs);
  if(history!==lastHistory){
    $('runsTotal').textContent=number(runs.length);
    $('myRuns').innerHTML=runs.map(r=>{
      const {title,description,date}=historyLabel(r);
      const status=({running:'실행 중',complete:'완료',partial:'일부 완료',failed:'오류',interrupted:'중단'})[r.status]||r.status;
      return `<div class="recentItem"><button data-run="${esc(r.id)}" title="${esc(r.id)}">
        <div class="line"><b>${esc(date||title)}</b>${pill(status,r.status==='complete'?'':r.status==='failed'?'warn':'neutral')}</div>
        <p>${esc([date?title:'',description].filter(Boolean).join(', '))}</p><small>${formatTime(r.elapsed,true)}</small>
        <strong>결과 열기 ↗</strong></button>
        ${r.status!=='running'?'<button class="deleteRun" data-delete="'+esc(r.id)+'" aria-label="'+esc(date)+' 실행 기록 삭제">삭제</button>':''}</div>`;
    }).join('')||'<p class="muted emptyHistory">아직 실행한 실험이 없습니다.</p>';
    lastHistory=history;
  }
  scanOptions(false);fields();
}
function historySetup(){
  $('reload').onclick=$('rescan').onclick=async e=>{
    const btn=e.currentTarget,label=btn.textContent;
    btn.disabled=true;btn.textContent='확인 중…';
    try{await getConfig()}
    finally{btn.disabled=false;btn.textContent=label}
  };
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
    $('removeName').textContent=[label.title,label.description,label.date,row.id].filter(Boolean).join(', ');
    dialog.showModal();
  };
  $('keepRun').onclick=()=>dialog.close();
  $('removeRun').onclick=async()=>{
    const id=dialog.dataset.removeId;
    $('removeRun').disabled=true;
    try{
      const r=await callAPI('delete-run',{id});
      if(r.deleted!==id)throw Error('다시 확인해 주세요.');
      if(runID===id){
        trail.length=0;runID='';pollNo++;jobs.clear();active=null;
        fetching=false;loading=false;$('loading').replaceChildren();$('loading').hidden=true;
        resetExplorer();updateStatus();
      }
      await getConfig();dialog.close();
    }catch(err){$('removeError').textContent=err.message}
    finally{$('removeRun').disabled=false}
  };
}
function showWait(node,label){
  node.innerHTML='<div class="uploadProgress"><div class="line"><span>'+esc(label)+'</span><small data-wait-since="'+performance.now()+'"></small></div>'+
    '<progress aria-label="'+esc(label)+'"></progress></div>';
}
// The browser measures bytes sent. Only a server response can confirm storage.
function sendWeight(file,family,status){
  const params=new URLSearchParams({model:family,name:file.name});
  status.className='';
  status.innerHTML='<div class="uploadProgress"><span></span><progress max="100" value="0" aria-label="파일 전송률"></progress></div>';
  const text=status.querySelector('span'),bar=status.querySelector('progress');
  text.textContent='서버로 전송 중 0%';
  return new Promise((resolve,reject)=>{
    const req=new XMLHttpRequest();
    req.open('POST','upload-checkpoint?'+params);
    req.setRequestHeader('Content-Type','application/octet-stream');
    req.setRequestHeader('X-MatFM','1');
    req.responseType='json';
    req.upload.onprogress=e=>{
      if(!e.lengthComputable)return;
      bar.value=Math.floor(e.loaded*100/e.total);
      text.textContent='서버로 전송 중 '+bar.value+'%';
    };
    req.upload.onload=()=>{
      showWait(status,family==='__storage__'?'파일 저장 중':'파일 형식 확인 중');
    };
    req.onerror=req.onabort=req.ontimeout=()=>reject(Object.assign(Error(),{issue:'connection'}));
    req.onload=()=>{
      const entry=req.response;
      if(req.status===200&&entry?.name===file.name&&(family==='__storage__'?entry.stored_only:entry.id))resolve(entry);
      else reject(Object.assign(Error(entry?.error||'서버에서 저장을 확인할 수 없어요.'),{issue:entry?.issue}));
    };
    req.send(file);
  });
}
function storedFile(status,entry,family,selected){
  const dir=entry.stored_only?'uploads':config.models.find(m=>m.id===family)?.checkpoint_dir;
  const path=[config.checkpoint_root,dir,entry.name].filter(Boolean).join('/');
  const note=entry.stored_only?
    '보관 전용 파일이에요. 실행하려면 <a href="https://github.com/ssmjun/matfm-live/blob/main/docs/model-setup.md#pt-파일로-평가하기" target="_blank" rel="noopener noreferrer">모델을 연결하세요 ↗</a>':
    selected?'이 파일을 선택했어요.':'자동 선택을 완료하지 못했어요. 모델 목록을 새로고침하고 저장한 파일을 선택하세요.';
  status.className='';
  status.innerHTML='<div class="storedFile"><strong>서버에 저장했어요</strong><code>'+esc(path)+'</code><div>'+note+'</div></div>';
}
async function putWeight(file){
  if(!file||busyLaunch||importing)return;
  $('importStatus').textContent='';
  const status=$('dropStatus');
  status.className='bad';
  if(umaFile(file.name)||/^(?:uma)[-_. ].*\.pt$/i.test(file.name)){status.innerHTML=diagnosticCard('uma');return}
  const family=file.name.endsWith('.pt')?'__storage__':file.name.endsWith('.json')?'composition':file.name.endsWith('.safetensors')?'chgnet_probe':'';
  const storage=family==='__storage__';
  if(!storage&&!config.models.some(m=>m.id===family&&m.can_import&&!m.disabled_reason)){
    status.innerHTML=diagnosticCard('file_type');return;
  }
  const max=storage?512:family==='composition'?1:8;
  if(!file.size){status.textContent='파일이 비어 있어요. 다른 파일을 선택하세요.';return}
  if(file.size>max*1048576){status.textContent='이 형식은 최대 '+max+' MiB까지 올릴 수 있어요.';return}
  if(extra.demo){status.textContent='미리보기에서는 파일을 전송하지 않아요. Studio에서 파일을 추가하세요.';return}
  importBusy(true);
  try{
    const entry=await sendWeight(file,family,status);
    const selected=!storage&&await refreshWeight(family,entry.id);
    storedFile(status,entry,family,selected);
  }catch(err){status.className='bad';showIssue(status,err,'파일 업로드 실패')}
  finally{importBusy(false)}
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
  $('suiteHint').hidden=$('enableWBM').disabled||$('enableMB').disabled;
  // Only the user opts into a benchmark, even for a single-suite model.
  if($('enableWBM').disabled)$('enableWBM').checked=false;
  if($('enableMB').disabled)$('enableMB').checked=false;
  $('benchWBM').textContent=$('enableWBM').disabled?'지원하지 않음':'5개 과제 지원';
  $('benchMB').textContent=$('enableMB').disabled?'지원하지 않음':(m.tasks||config.tasks).length+'개 과제 지원';
  $('modelTag').textContent=benchmarkLabel(m);
  $('selectedModel').textContent=friendly(m);
  $('device').innerHTML=(m.devices||['cpu']).map(s=>`<option value="${esc(s)}">${esc(s.toUpperCase())}</option>`).join('');
  $('device').disabled=$('device').options.length<=1;
  $('deviceLock').hidden=!$('device').disabled;
  const allowed=m.tasks??config.tasks;
  $('allTasks').disabled=!allowed.length;
  for(const b of $('taskSet').querySelectorAll('input')){
    b.disabled=!allowed.includes(b.value);
    b.checked=!b.disabled&&b.value==='matbench_steels';
  }
  if(!selectedTasks().length&&allowed.length)$('taskSet').querySelector('input:not(:disabled)').checked=true;
  scanOptions(true);fields();
}
function getPlan(){
  const m=currentModel(),mb=$('enableMB').checked,wbm=$('enableWBM').checked;
  const suite=mb&&wbm?'auto':mb?'matbench':wbm?'discovery':'', scope=wbm?$('wbmScope').value:'preview';
  const md=wbm&&$('timeMD').checked;
  const data={model:m.id,suite,tasks:mb?selectedTasks():[],device:$('device').value,
    discovery_tasks:wbm&&$('discoveryAll').checked?'all':'wbm',wbm_scope:scope,limit:wbm?(scope==='full'?256963:+$('nWBM').value):1,steps:wbm?(scope==='preview'?+$('nSteps').value:500):1,md_steps:md?+$('nMD').value:0,dt_fs:md?+$('dtMD').value:1};
  if(m.requires_checkpoint)data.checkpoint=$('checkpoint').value;
  const valid=(n,max)=>Number.isInteger(n)&&n>=1&&n<=max;
  let msg='';
  if(!mb&&!wbm){
    const action=extra.demo?'예제를 보려면':studio?'실행하려면':'명령을 만들려면';
    msg=action+' ‘평가 범위’에서 벤치마크를 선택해 주세요.';
  }else if(m.disabled_reason)msg=m.disabled_reason;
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
  const dir=m.checkpoint_dir?m.checkpoint_dir+'/':'';
  $('weightMeta').textContent=extra.demo?'예제 체크포인트':!studio?'설치 후 예제 생성 명령으로 준비할 수 있습니다.':
    f?[(f.size>=1048576?fixed(f.size/1048576,2)+' MiB':fixed(f.size/1024,1)+' KiB'),new Date(f.mtime*1000).toLocaleString('ko-KR')+' 수정',dir?config.checkpoint_root+'/'+dir:'서버에 저장됨'].join('　'):
    (dir?config.checkpoint_root+'/'+dir:'등록된 폴더')+'에 파일을 넣으면 5초 안에 목록에 표시돼요.';
  $('pickTasks').hidden=!mb;$('pickCrystal').hidden=!wbm;$('mdValues').hidden=!md;
  $('mdLabel').innerHTML=md&&d.md_steps>0&&d.dt_fs>0?`각 셀에서 ${physical(d.md_steps*d.dt_fs)} 동안의 움직임을 계산해요. 처음 10스텝은 예열로 제외해요.`:'';
  $('nChosen').textContent=number(d.tasks.length)+' / '+(m.tasks?.length??config.tasks.length)+'개';
  $('addSDK').hidden=!(m.preset&&(!studio||!m.installed));
  $('sdkCmd').textContent=m.preset?'python -m pip install -e ".[all,'+m.preset+']"':'';
  const official=d.wbm_scope!=='preview',full=d.wbm_scope==='full';
  const unsupported=m.preset&&($('wbmScope').value==='preview'||!['mace_mpa','mattersim_5m'].includes(m.id))||
    m.id==='chgnet_probe'&&f?.name==='chgnet-r2scan.safetensors';
  // The calculator determines energy compatibility for uploaded weights and registered modules.
  const conditional=!m.preset&&!['chgnet','both'].includes(m.id);
  const allDiscovery=d.discovery_tasks==='all';
  const hint=[];
  if(unsupported)hint.push('이 모델은 에너지 기준이 달라 WBM에서 구조 최적화만 평가해요.');
  else if(conditional&&m.id!=='chgnet_probe')hint.push('에너지 기준이 맞는 모델에서 결정 안정성도 평가해요.');
  if(allDiscovery&&!extra.demo)hint.push(official?'추가 과제 3개는 전체 기준 데이터를 받아 계산하므로 시간이 오래 걸려요.':'추가 과제 3개도 작은 예제로 실행해요.');
  $('discHint').textContent=hint.join(' ');
  $('discHint').hidden=!hint.length;
  $('scopeHint').hidden=!!extra.demo;
  $('scopeHint').textContent=full?'처음 실행하면 WBM 데이터를 다운로드해요.':
    official?'물질 수가 같으면 매번 같은 표본으로 평가해요.':'산화물 예제로 구조가 어떻게 변하는지 확인할 수 있어요.';
  $('rankSource').hidden=!full||unsupported;
  $('methodNote').textContent=official?'최대 힘이 '+(m.id==='mattersim_5m'?'0.02':'0.05')+' eV/Å 미만이면 멈춰요':'초기 구조 평가도 포함해요';
  $('modelTag').textContent=benchmarkLabel(m);
  $('selectedModel').textContent=(m.id==='chgnet_probe'&&f?.name==='chgnet-0.3.0.safetensors')?'CHGNet 0.3.0':friendly(m);
  const captions={
    chgnet_probe:'Discovery는 에너지와 힘, 응력을 계산해요. Matbench는 과제별 예측기를 따로 학습해요.',
    composition:'원소별 특징을 고정하고 과제와 폴드마다 새 예측기를 학습합니다. 입력은 원소 비율입니다.',
    both:'물성 예측은 ExtraTrees, 구조 최적화와 MD는 CHGNet을 사용합니다. 장치 선택은 CHGNet에 적용됩니다.',
    baseline:'원소별 원자 비율로 다섯 폴드에서 ExtraTrees를 각각 학습합니다.',
    chgnet:'내장 CHGNet 0.3.0 가중치로 구조를 최적화합니다.'
  };
  $('modelCaption').textContent=m.preset?'처음 실행하면 모델 가중치를 서버에 다운로드해요.':captions[m.id]||'서버에 등록한 Python 모듈로 지원 과제를 평가합니다.';
  const plan=[];
  $('planModel').textContent=(f?.name||m.label).replaceAll('\u00b7',' ').replace(/\.safetensors$|\.json$/,'');
  $('planDevice').textContent=d.device.toUpperCase();
  if(wbm)plan.push([scopeNames[d.wbm_scope],number(d.limit)+'개, 구조당 '+(official?'최대 500스텝':number(d.steps)+'회')]);
  if(allDiscovery)plan.push(['Discovery 추가 과제',official?'포논과 열전도도, 분자동역학, 이원자 분자':'MgO 열전도도, 구리 분자동역학, 이원자 분자 3종']);
  if(mb)plan.push(['Matbench v0.1',number(d.tasks.length)+'개 과제, '+number(d.tasks.length*5)+'개 폴드']);
  if(md)plan.push(['MD 계산 속도 측정','10원자 셀과 80원자 셀에서 각각 '+number(d.md_steps)+'스텝']);
  if(wbm||mb)plan.push(extra.demo?['저장된 예제 열기','선택한 모델이나 평가 범위가 예제와 다를 수 있어요.']:['결과 확인 및 저장','점수와 실행 기록, 리포트']);
  $('planList').innerHTML=plan.map(([a,b],i)=>`<li><span>${i+1}</span><div><b>${esc(a)}</b><small>${esc(b)}</small></div></li>`).join('');
  $('formHint').textContent=msg;
  $('formHint').classList.toggle('awaitingSuite',!mb&&!wbm);
  const running=!!config.runs?.some(r=>r.status==='running');
  $('launch').disabled=!!msg||busyLaunch||importing||running;
  if(studio)syncImportControls();
  $('launch').textContent=studio?(running?'기존 작업 진행 중':busyLaunch?'시작하는 중…':extra.demo?'예제 결과 열기  →':full?'전체 256,963개 평가 시작 →':'평가 시작  →'):'실행 명령 복사';
  if(!studio){
    const args=['python -m matfm_live run --model',m.module||m.id,'--suite',d.suite];
    if(f)args.push('--checkpoint','checkpoints/'+dir+f.name);
    if(mb)args.push('--task',d.tasks.length===13?'all':d.tasks.join(','));
    if(wbm)args.push('--wbm-scope',d.wbm_scope,'--limit',d.limit,'--steps',d.steps);
    if(allDiscovery)args.push('--discovery-tasks','all');
    if(m.requires_checkpoint||wbm)args.push('--device',d.device);
    if(md)args.push('--md-steps',d.md_steps,'--dt-fs',d.dt_fs);
    $('commandText').textContent=msg?'—':args.join(' ');
  }
}
function setupScope(){
  const v=$('wbmScope').value,all=v==='full',preview=v==='preview';
  const limit=all?256963:preview?96:256962;
  $('nWBM').value=all?256963:96;
  $('nWBM').max=limit;$('nWBM').min=all?256963:1;$('nWBM').readOnly=all;
  $('nSteps').value=preview?80:500;$('nSteps').readOnly=!preview;
  $('numberLock').hidden=!all;$('stepLock').hidden=preview;
  $('stepName').textContent=preview?'구조당 평가 횟수':'최대 최적화 스텝';
  $('countRange').textContent=all?'WBM 전체 물질':'1개부터 '+number(limit)+'개까지';
  $('presets').innerHTML=(all?[]:preview?[3,12,48,96]:[1,96,1000,10000,256962]).map(x=>'<button data-count="'+x+'">'+number(x)+'</button>').join('');
}
function drawStudio(){
  const models=config.models;
  const first=models.find(m=>m.id==='chgnet_probe'&&!m.disabled_reason&&m.checkpoints?.some(f=>f.name==='chgnet-0.3.0.safetensors'))||
    models.find(m=>!m.disabled_reason&&m.checkpoints?.length)||models.find(m=>m.id==='chgnet')||models.find(m=>!m.disabled_reason);
  const section=(name,set)=>set.length?`<optgroup label="${name}">${set.map(m=>`<option value="${esc(m.id)}" ${m.disabled_reason||studio&&m.preset&&!m.installed?'disabled':''}>${esc(m.disabled_reason?friendly(m)+' (미지원)':modelTitle(m))}</option>`).join('')}</optgroup>`:'';
  const rest=models.filter(m=>m!==first&&m.id!=='both'&&!(first.id==='chgnet_probe'&&m.id==='chgnet'));
  const options=section('기본 모델',[first])+section('Matbench 전용',rest.filter(m=>m.suites.length===1&&m.suites.includes('matbench')))+
      section('Discovery 전용',rest.filter(m=>m.suites.length===1&&m.suites.includes('discovery')))+
      section('등록한 모델',rest.filter(m=>m.suites.length!==1));
  $('studio').innerHTML=`<div class="heading studioHead"><div><h1>${studio?'새 실험':'실행 설정'}</h1>
     ${extra.demo?'<p class="muted">데모에서는 새로 계산하지 않고 저장된 예제를 열어요.</p>':studio?'':'<p class="muted">설정을 고르면 서버에서 실행할 명령을 만들 수 있어요.</p>'}</div>
     ${studio?'<button class="btn" id="historyJump">↺ 이전 실행 보기 <b id="runsTotal"></b></button>':''}</div>
   <div class="launchGrid"><div>
   <section class="card pad setupCard">
   <div class="line"><h2>모델</h2><div class="fileTools">${studio?'<button class="jump" id="rescan">새로고침 ↻</button>':''}<button class="jump" id="changeModel" aria-expanded="false">다른 모델 보기 ▾</button></div></div>
   <div class="selectGrid"><div class="modelBox"><b id="selectedModel"></b><span class="pill" id="modelTag"></span>
   <select id="model" hidden aria-label="다른 모델 선택">${options}</select></div>
   <label><span>장치<span class="fixedTag" id="deviceLock" hidden>고정</span></span><select id="device"></select></label></div>
   <div id="weights"><div class="line"><label for="checkpoint">체크포인트</label><span id="fileCount"></span></div>
    <select id="checkpoint"></select><small id="weightMeta"></small></div>
   <p class="muted" id="modelCaption"></p>
    ${studio?`<input type="file" accept=".safetensors,.json,.pt" id="weightFile" hidden>
    <div class="weightInputs">
    <button type="button" id="dropZone"><b>체크포인트를 여기에 놓거나 <u>파일을 선택하세요</u></b>
      <small>CHGNet .safetensors, 원소 임베딩 .json, 보관용 .pt</small></button>
    <div role="status" id="dropStatus"></div>
    <div id="importBox">
      <div class="fileTools"><input id="sourceURL" aria-label="Hugging Face 또는 GitHub 주소" type="url" autocomplete="off" maxlength="2048" spellcheck="false" placeholder="Hugging Face 링크 입력" aria-describedby="importStatus">
      <button class="btn" type="button" id="addWeight" disabled>가져오기</button></div>
      <div id="repoFiles" hidden><label for="repoFile">가져올 파일</label><select id="repoFile"></select></div>
      <div role="status" id="importStatus"></div>
      <div id="recentLinks"></div>
    </div></div>`:''}
   <div id="addSDK" hidden><code id="sdkCmd" class="setup"></code><small>MACE와 MatterSim을 함께 쓸 때는 각각 별도 가상환경에 설치하세요. 준비 후 Studio를 다시 시작하세요.</small></div>
   </section>
   <section class="card pad setupCard">
   <div class="line"><h2>평가 범위</h2><small id="suiteHint">두 벤치마크를 함께 선택할 수 있어요.</small></div>
   <div id="chooseSuites">
   <section class="suiteCard">
    <label class="suiteToggle"><input id="enableWBM" type="checkbox" autocomplete="off" aria-controls="pickCrystal">
     <span><span id="discoveryTitle">Matbench Discovery</span><small id="benchWBM"></small></span></label>
    <div class="suiteOptions" id="pickCrystal" role="group" aria-labelledby="discoveryTitle" hidden>
    <fieldset class="discSelect" aria-describedby="discoveryTasks"><legend>Discovery 과제 선택</legend>
    <p id="discoveryTasks">기본으로는 5개 과제 중 WBM 데이터를 쓰는 2개만 실행해요. 전체 과제를 선택하면 5개를 모두 실행해요.</p>
    <div>
      <label><input type="radio" id="discoveryWBM" name="discoverySet" checked><span>WBM만 (기본 2개)<small>결정 안정성과 구조 최적화</small></span></label>
      <label><input type="radio" id="discoveryAll" name="discoverySet"><span>전체 과제 (5개)<small>WBM 2개에 이원자 분자, 분자동역학, 포논과 열전도도 추가</small></span></label>
    </div><p id="discHint" hidden></p></fieldset>
    <div class="line"><h3>WBM 평가 범위</h3><select id="wbmScope" aria-label="WBM 평가 범위"><option value="full">전체 (256,963개)</option><option value="sample">일부 직접 지정</option><option value="preview">산화물 예제 (1~96개)</option></select></div>
    <div class="wbmInputs"><label><span>물질 수<span class="fixedTag" id="numberLock" hidden>고정</span></span><input type="number" inputmode="numeric" id="nWBM"><small id="countRange"></small></label>
    <label><span><span id="stepName"></span><span class="fixedTag" id="stepLock" hidden>고정</span></span><input type="number" min="1" max="10000" inputmode="numeric" id="nSteps"><small id="methodNote"></small></label></div>
    <div id="presets"></div>
    <p class="muted" id="scopeHint"></p>
    <p class="rankNote" id="rankSource" hidden><a href="https://matbench-discovery.materialsproject.org/?sort=-F1" target="_blank" rel="noopener noreferrer">공식 F1 표 ↗</a> (고유 원형 215,488개, 힘 예측 모델)</p>
    <div class="mdOption">
     <label><input type="checkbox" id="timeMD" aria-controls="mdValues" aria-describedby="mdHelp">분자동역학(MD) 계산 속도 측정</label>
     <p id="mdHelp">모델이 원자의 움직임을 한 스텝 계산하는 데 실제로 걸린 시간을 재요. 원자 10개가 든 Yb₂CrSbO₆ 기본 셀과 이를 2×2×2로 반복한 80원자 셀을 비교해요.</p>
     <div id="mdValues" hidden><div class="inputs"><label>셀별 MD 스텝<input type="number" id="nMD" value="60" min="1"></label><label>시간 간격 Δt<input type="number" min="0.001" step="any" value="1" id="dtMD">fs</label></div><div class="muted" id="mdLabel"></div></div>
    </div>
    </div>
   </section>
   <section class="suiteCard">
    <label class="suiteToggle"><input id="enableMB" type="checkbox" autocomplete="off" aria-controls="pickTasks">
     <span><span id="matbenchTitle">Matbench</span><small id="benchMB"></small></span></label>
    <div class="suiteOptions" id="pickTasks" role="group" aria-labelledby="matbenchTitle" hidden>
     <div class="line"><h3>Matbench 과제 선택 <small id="nChosen"></small></h3><button id="allTasks" class="jump">전체 선택 / 해제</button></div>
     <p class="muted">과제마다 공식 5개 폴드를 사용해요.${extra.demo?'':' 처음 실행하면 선택한 과제의 데이터를 다운로드해요.'}</p>
     <div id="taskSet">${config.tasks.map(k=>{
       const t=mbTarget(k),id=k.replace(/^matbench_/,'');
       return `<label><input type="checkbox" value="${esc(k)}"><span>${esc(t?.label||k)}<small>${esc(t?t.source+' / '+id:id)}</small></span></label>`;
     }).join('')}</div>
    </div>
   </section>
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
   <div id="formHint" role="status"></div><div id="launchError" role="alert" class="bad"></div><button id="launch" class="btn primary" aria-describedby="formHint" disabled></button></div></section>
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
  $('enableWBM').onchange=$('enableMB').onchange=fields;
  $('wbmScope').onchange=()=>{setupScope();fields()};
  $('presets').onclick=e=>{if(e.target.dataset.count){$('nWBM').value=e.target.dataset.count;fields()}};
  $('wbmScope').value='preview';
  setupScope();
  $('studio').oninput=ev=>{
    if(ev.target.id==='model')return;
    if(ev.target.id==='checkpoint')lostWeight=false;
    $('launchError').textContent='';
    if(ev.target.id!=='enableMB'&&ev.target.id!=='enableWBM')fields();
  };
  $('allTasks').onclick=()=>{
    const boxes=[...$('taskSet').querySelectorAll('input:not(:disabled)')];
    const on=!boxes.every(b=>b.checked);boxes.forEach(b=>b.checked=on);fields();
  };
  if(studio){
    historySetup();dropSetup();linkSetup();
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
    const plan=getPlan();if(plan.msg||busyLaunch||importing)return;
    busyLaunch=true;$('launchError').textContent='';fields();
    try{
      const ans=await callAPI('run',plan.data);openRun(ans.id);await getConfig();
    }catch(e){showIssue($('launchError'),e);await getConfig()}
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
  }catch(e){showAlert('',e.issue||'connection')}
}
function configureOffline(){
  const tasks=Object.keys(labels).filter(k=>k!=='WBM').map(k=>'matbench_'+k);
  const files=names=>names.map(name=>({id:name,name}));
  const both=['matbench','discovery'],devices=['cpu','cuda'];
  config={tasks,models:[
    {id:'chgnet_probe',module:'examples.chgnet_probe',label:'CHGNet, 체크포인트',suites:both,devices,requires_checkpoint:true,checkpoint_dir:'chgnet',checkpoints:files(['chgnet-0.3.0.safetensors','chgnet-r2scan.safetensors'])},
    {id:'mace_mpa',label:'MACE-MPA-0 Medium',preset:'mace',suites:['discovery'],devices,module:'examples.mace_mpa'},
    {id:'mace_mp',label:'MACE-MP-0b3 Medium',preset:'mace',suites:['discovery'],devices,module:'examples.mace_mp'},
    {id:'mattersim_1m',label:'MatterSim v1 1M',preset:'mattersim',suites:['discovery'],devices,module:'examples.mattersim_1m'},
    {id:'mattersim_5m',label:'MatterSim v1 5M',preset:'mattersim',suites:['discovery'],devices,module:'examples.mattersim_5m'},
    {id:'composition',module:'examples.composition_weights',label:'조성 기반 예제, 체크포인트',suites:['matbench'],requires_checkpoint:true,checkpoint_dir:'composition',checkpoints:files(['periodic-pca-3.json','periodic-pca-6.json'])},
    {id:'both',label:'ExtraTrees + CHGNet',suites:both,devices},
    {id:'baseline',label:'ExtraTrees',suites:['matbench']},
    {id:'chgnet',label:'CHGNet 0.3.0',suites:['discovery'],devices}
  ]};
  $('studioTab').hidden=false;$('studioTab').textContent='실행 설정';drawStudio();
}
setInterval(()=>{if(studio&&view==='studio'&&!document.hidden&&!busyLaunch&&!importing)getConfig()},5000);

function chooseWeight(family,id){
  const model=config.models.find(m=>m.id===family&&m.can_import&&!m.disabled_reason);
  const file=model?.checkpoints.find(f=>f.id===id);
  if(!file)return false;
  if(currentModel()!==model){$('model').value=family;suiteOptions()}
  else scanOptions(false);
  $('checkpoint').value=id;
  if($('checkpoint').value!==id)return false;
  lostWeight=false;fields();
  return true;
}
async function refreshWeight(family,id){
  // Storage has already succeeded. A failed refresh only affects auto-selection.
  let cfg;
  try{cfg=await callAPI('config')}catch{return false}
  ++readCount;config=cfg;
  return chooseWeight(family,id);
}
function syncImportControls(){
  const locked=importing||busyLaunch;
  const parsed=parseCheckpointLink($('sourceURL').value);
  const unavailable=parsed.family&&!config.models.some(m=>m.id===parsed.family&&m.can_import&&!m.disabled_reason);
  for(const id of ['model','changeModel','sourceURL','repoFile','dropZone','rescan'])$(id).disabled=locked;
  for(const b of $('recentLinks').querySelectorAll('button'))b.disabled=locked;
  $('checkpoint').disabled=locked||!currentModel()?.checkpoints?.length;
  $('addWeight').disabled=locked||!!parsed.issue||!!unavailable;
  return unavailable?'file_type':parsed.issue;
}
function importBusy(on){
  importing=on;
  fields();
}
function recentCheckpoints(){
  // Keep only normalized public addresses and local file revisions. Never include them in reports.
  const key='matfm-live.links.v1'+(extra.demo?'.demo':'');
  let links=[];
  try{
    const stored=JSON.parse(localStorage.getItem(key));
    if(Array.isArray(stored))for(const row of stored){
      const link=parseCheckpointLink(row?.url);
      if(!link.url||links.some(item=>item.url===link.url))continue;
      links.push({url:link.url,id:/^[a-f0-9]{64}$/.test(row.id)?row.id:''});
      if(links.length===5)break;
    }
  }catch{} // Private windows and file previews can disable storage.
  function save(){
    try{
      if(links.length)localStorage.setItem(key,JSON.stringify(links));
      else localStorage.removeItem(key);
    }catch{}
  }
  return {
    get entries(){return links},
    remember(url,id=''){
      const link=parseCheckpointLink(url);
      if(!link.url)return;
      url=link.url;
      links=[{url,id},...links.filter(item=>item.url!==url)].slice(0,5);save();
    },
    remove(url){links=links.filter(item=>item.url!==url);save()}
  };
}
function linkSetup(){
  const input=$('sourceURL'),button=$('addWeight'),status=$('importStatus');
  const select=$('repoFile'),history=recentCheckpoints();
  function reset(){
    input.removeAttribute('aria-invalid');
    $('repoFiles').hidden=true;select.replaceChildren();
    $('dropStatus').textContent='';status.className='';status.textContent='';
  }
  function hint(issue,context='가져오기 전 확인'){
    if(issue==='credentials')input.value='';
    input.setAttribute('aria-invalid','true');
    status.className='bad';status.innerHTML=diagnosticCard(issue,context);
  }
  function checkLink(finished=false){
    const issue=syncImportControls();
    if(!input.value.trim()||!issue)return;
    if(finished||issue==='uma'||issue==='credentials')hint(issue);
    else{
      status.className='hint';
      status.textContent='모델이나 파일의 전체 주소를 입력하세요.';
    }
  }
  function renderLinks(){
    const box=$('recentLinks');
    box.replaceChildren();
    if(!history.entries.length)return;
    const title=document.createElement('h3');title.textContent='최근 링크';box.append(title);
    for(const {url,id} of history.entries){
      const row=document.createElement('div');row.className='recentLink';
      const open=document.createElement('button'),remove=document.createElement('button');
      open.type=remove.type='button';open.title=url;
      open.textContent=url.replace(/^https:\/\/(?:huggingface\.co\/)?/,'');
      open.onclick=()=>{
        if(importing||busyLaunch)return;
        reset();input.value=url;checkLink(true);input.focus();
        const model=id&&config.models.find(m=>m.checkpoints?.some(f=>f.id===id));
        if(model&&chooseWeight(model.id,id))status.textContent='서버에 저장된 체크포인트를 선택했어요.';
      };
      remove.textContent='×';remove.title='링크 기록 삭제';
      remove.setAttribute('aria-label',open.textContent+' 링크 기록 삭제');
      remove.onclick=()=>{
        if(importing)return;
        history.remove(url);renderLinks();
        if(input.value===url){input.value='';reset();checkLink()}
        input.focus();
      };
      row.append(open,remove);box.append(row);
    }
  }
  input.oninput=e=>{
    reset();
    checkLink(e.inputType==='insertFromPaste'||e.inputType==='insertFromDrop');
  };
  input.onblur=()=>{if(status.className==='hint')checkLink(true)};
  input.onkeydown=e=>{
    if(e.key!=='Enter'||e.isComposing)return;
    e.preventDefault();
    if(button.disabled)checkLink(true);
    else button.click();
  };
  button.onclick=async()=>{
    if(importing||busyLaunch)return;
    const source=parseCheckpointLink(input.value);
    if(source.issue){hint(source.issue);return}
    $('dropStatus').textContent='';status.className='';
    if(extra.demo){
      history.remember(source.url);renderLinks();
      status.textContent='미리보기에는 링크만 남아요. 파일을 받으려면 Studio에서 같은 주소를 입력하세요.';
      return;
    }
    importBusy(true);
    try{
      let file=source;
      if(source.repo){
        if(!select.options.length){
          showWait(status,'모델 파일 검색 중');
          const {files}=await callAPI('list-checkpoints',{url:source.url});
          if(!files.length){hint('file_type','서버에서 확인한 결과');return}
          for(const item of files)select.add(new Option(item.name,item.url));
          if(files.length>1){
            $('repoFiles').hidden=false;
            status.textContent='파일을 하나 고르고 가져오기를 눌러 주세요.';return;
          }
        }
        file=parseCheckpointLink(select.value);
      }
      if(file.issue){hint(file.issue,'서버에서 확인한 결과');return}
      const {family,url}=file;
      if(!family||!config.models.some(m=>m.id===family&&m.can_import&&!m.disabled_reason)){hint('file_type');return}
      showWait(status,'파일 다운로드 및 형식 확인 중');
      const entry=await callAPI('import-checkpoint',{model:family,url});
      const selected=await refreshWeight(family,entry.id);
      history.remember(source.url,entry.id);renderLinks();
      input.value='';reset();storedFile(status,entry,family,selected);
    }catch(error){status.className='bad';showIssue(status,error,'가져오기 실패')}
    finally{importBusy(false);if(!$('repoFiles').hidden)select.focus()}
  };
  renderLinks();
}
