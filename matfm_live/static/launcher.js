// Static reports generate commands only. Studio reads a server-side model registry.
'use strict';
let importing=false, busyLaunch=false, readCount=0, observedFiles='', lastHistory='', lostWeight=false;
const selectedTasks=()=>Array.from($('taskSet').querySelectorAll('input:checked:not(:disabled)')).map(b=>b.value);
function currentModel(){return config?.models.find(m=>m.id===$('model')?.value)}
const scopeNames={
  get full(){return tr('WBM 전체','Full WBM')},
  get sample(){return tr('WBM 표본','WBM sample')},
  get preview(){return tr('산화물 예제','Oxide example')}
};
const benchmarkLabel = m => m.suites.length>1?tr('두 벤치마크','Both benchmarks'):m.suites[0]==='discovery'?tr('Discovery 전용','Discovery only'):tr('Matbench 전용','Matbench only');
const friendly = m => ({chgnet_probe:'CHGNet',chgnet:'CHGNet 0.3.0',composition:tr('원소 임베딩','Element embeddings'),our_model:tr('사용자 모듈 예제','Custom module example')})[m?.id]||m?.label||'';
const modelTitle = m => friendly(m).replaceAll('\u00b7',' ')+(m.preset&&studio&&!m.installed?tr(' (설치 필요)',' (installation required)'):'');
function historyLabel(r){
  const m=config.models.find(m=>m.id===r.model);
  const title=r.checkpoint==='chgnet-0.3.0.safetensors'?'CHGNet 0.3.0':r.checkpoint||friendly(m)||r.model;
  const parts=[];
  if(r.discovery_tasks==='all')parts.push(tr('Discovery 전체 과제','All Discovery tasks'));
  if(r.limit)parts.push((scopeNames[r.wbm_scope]||'WBM')+' '+number(r.limit)+tr('개',''));
  if(r.tasks?.length)parts.push(r.tasks.length===1?(labels[r.tasks[0].replace(/^matbench_/,'')]||r.tasks[0]):'Matbench '+r.tasks.length+tr('과제',' tasks'));
  const stamp=runStamp(r.created);
  const legacy=/^(\d{8})-(\d\d)(\d\d)\d\d-[a-f0-9]{12}$/.exec(r.id);
  const date=stamp?stamp+' KST':legacy?legacy[1]+'_'+legacy[2]+'h'+legacy[3]+tr('m (서버 시각)','m (server time)'):'';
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
      const status=({running:tr('실행 중','Running'),complete:tr('완료','Complete'),partial:tr('일부 완료','Partial'),failed:tr('오류','Error'),interrupted:tr('중단','Interrupted')})[r.status]||r.status;
      return `<div class="recentItem"><button data-run="${esc(r.id)}" title="${esc(r.id)}">
        <div class="line"><b>${esc(date||title)}</b>${pill(status,r.status==='complete'?'':r.status==='failed'?'warn':'neutral')}</div>
        <p>${esc([date?title:'',description].filter(Boolean).join(', '))}</p><small>${formatTime(r.elapsed,true)}</small>
        <strong>${tr('결과 열기','Open results')} ↗</strong></button>
        ${r.status!=='running'?'<button class="deleteRun" data-delete="'+esc(r.id)+'" aria-label="'+esc(date)+' '+tr('실행 기록 삭제','Delete run')+'">'+tr('삭제','Delete')+'</button>':''}</div>`;
    }).join('')||'<p class="muted emptyHistory">'+tr('아직 실행한 실험이 없습니다.','No runs yet.')+'</p>';
    lastHistory=history;
  }
  scanOptions(false);fields();
}
function historySetup(){
  $('reload').onclick=$('rescan').onclick=async e=>{
    const btn=e.currentTarget;
    btn.disabled=true;btn.textContent=tr('확인 중…','Checking…');
    try{await getConfig()}
    finally{btn.disabled=false;btn.textContent=btn.id==='rescan'?tr('새로고침 ↻','Refresh ↻'):tr('새로고침','Refresh')}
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
      if(r.deleted!==id)throw Error(tr('다시 확인해 주세요.','Check again.'));
      if(runID===id){
        trail.length=0;runID='';pollNo++;jobs.clear();active=null;
        fetching=false;loading=false;$('loading').replaceChildren();$('loading').hidden=true;
        resetExplorer();updateStatus();
      }
      await getConfig();dialog.close();
    }catch(err){$('removeError').textContent=serverMessage(err.message)}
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
  status.innerHTML='<div class="uploadProgress"><span></span><progress max="100" value="0" aria-label="'+tr('파일 전송률','Upload progress')+'"></progress></div>';
  const text=status.querySelector('span'),bar=status.querySelector('progress');
  text.textContent=tr('서버로 전송 중 0%','Uploading 0%');
  return new Promise((resolve,reject)=>{
    const req=new XMLHttpRequest();
    req.open('POST','upload-checkpoint?'+params);
    req.setRequestHeader('Content-Type','application/octet-stream');
    req.setRequestHeader('X-MatFM','1');
    req.responseType='json';
    req.upload.onprogress=e=>{
      if(!e.lengthComputable)return;
      bar.value=Math.floor(e.loaded*100/e.total);
      text.textContent=tr('서버로 전송 중 ','Uploading ')+bar.value+'%';
    };
    req.upload.onload=()=>{
      showWait(status,family==='__storage__'?tr('파일 저장 중','Saving file'):tr('파일 형식 확인 중','Checking file format'));
    };
    req.onerror=req.onabort=req.ontimeout=()=>reject(Object.assign(Error(),{issue:'connection'}));
    req.onload=()=>{
      const entry=req.response;
      if(req.status===200&&entry?.name===file.name&&(family==='__storage__'?entry.stored_only:entry.id))resolve(entry);
      else reject(Object.assign(Error(entry?.error||tr('서버에서 저장을 확인할 수 없어요.','The server did not confirm the save.')),{issue:entry?.issue}));
    };
    req.send(file);
  });
}
function storedFile(status,entry,family,selected){
  const dir=entry.stored_only?'uploads':config.models.find(m=>m.id===family)?.checkpoint_dir;
  const path=[config.checkpoint_root,dir,entry.name].filter(Boolean).join('/');
  const note=entry.stored_only?
    tr('보관 전용 파일이에요. 실행하려면 ','Stored only. To run it, ')+
    '<a href="https://github.com/ssmjun/matfm-live/blob/'+tr('main','english')+'/docs/model-setup.md" target="_blank" rel="noopener noreferrer">'+tr('모델을 연결하세요 ↗','connect your model ↗')+'</a>':
    selected?tr('이 파일을 선택했어요.','File selected.'):tr('자동 선택을 완료하지 못했어요. 모델 목록을 새로고침하고 저장한 파일을 선택하세요.','Refresh the model list and select the saved file.');
  status.className='';
  status.innerHTML='<div class="storedFile"><strong>'+tr('서버에 저장했어요','Saved on the server')+'</strong><code>'+esc(path)+'</code><div>'+note+'</div></div>';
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
  if(!file.size){status.textContent=tr('파일이 비어 있어요. 다른 파일을 선택하세요.','This file is empty. Choose a different file.');return}
  if(file.size>max*1048576){status.textContent=tr('이 형식은 최대 ','The upload limit for this format is ')+max+tr(' MiB까지 올릴 수 있어요.',' MiB.');return}
  if(extra.demo){status.textContent=tr('미리보기에서는 파일을 전송하지 않아요. Studio에서 파일을 추가하세요.','The demo does not upload files. Add the file in Studio.');return}
  importBusy(true);
  try{
    const entry=await sendWeight(file,family,status);
    const selected=!storage&&await refreshWeight(family,entry.id);
    storedFile(status,entry,family,selected);
  }catch(err){status.className='bad';showIssue(status,err,tr('파일 업로드 실패','Upload failed'))}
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
    else $('dropStatus').textContent=tr('파일을 하나씩 올려주세요.','Upload one file at a time.');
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
  $('checkpoint').innerHTML='<option value=""></option>'+
       files.map(f=>`<option value="${esc(f.id)}">${esc(f.name)}</option>`).join('');
  const stock=m.id==='chgnet_probe'&&files.find(f=>f.name==='chgnet-0.3.0.safetensors');
  if(!lostWeight&&old)$('checkpoint').value=old;
  else if(!lostWeight&&fresh&&stock)$('checkpoint').value=stock.id;
  else if(!lostWeight&&files.length===1)$('checkpoint').value=files[0].id;
  $('checkpoint').disabled=!files.length;
  describeFiles(files);
}
function describeFiles(files){
  const placeholder=$('checkpoint').options[0];
  if(placeholder)placeholder.textContent=files.length?tr('파일 선택','Choose a file'):tr('호환되는 파일 없음','No compatible files');
  $('fileCount').textContent=(studio&&!extra.demo?tr('서버 ','On server: '):tr('예제 ','Examples: '))+files.length+tr('개','');
}
function suiteOptions(){
  const m=currentModel();
  $('enableMB').disabled=!m.suites.includes('matbench');
  $('enableWBM').disabled=!m.suites.includes('discovery');
  // Only the user opts into a benchmark, even for a single-suite model.
  if($('enableWBM').disabled)$('enableWBM').checked=false;
  if($('enableMB').disabled)$('enableMB').checked=false;
  describeBenchmarks(m);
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
function describeBenchmarks(m){
  $('suiteHint').hidden=$('enableWBM').disabled||$('enableMB').disabled;
  $('benchWBM').textContent=$('enableWBM').disabled?tr('지원하지 않음','Not supported'):tr('5개 과제 지원','5 tasks supported');
  $('benchMB').textContent=$('enableMB').disabled?tr('지원하지 않음','Not supported'):(m.tasks||config.tasks).length+tr('개 과제 지원',(m.tasks||config.tasks).length===1?' task supported':' tasks supported');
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
    msg=extra.demo?tr('예제를 보려면 ‘평가 범위’에서 벤치마크를 선택해 주세요.','Select a benchmark to open an example.'):
      studio?tr('실행하려면 ‘평가 범위’에서 벤치마크를 선택해 주세요.','Select a benchmark to start the evaluation.'):
      tr('명령을 만들려면 ‘평가 범위’에서 벤치마크를 선택해 주세요.','Select a benchmark to generate a command.');
  }else if(m.disabled_reason)msg=serverMessage(m.disabled_reason);
  else if(studio&&m.preset&&!m.installed)msg=tr('서버에 ','Connect the ')+(m.preset==='mace'?'MACE':'MatterSim')+tr(' 환경을 연결하세요.',' environment on the server.');
  else if(m.requires_checkpoint&&!data.checkpoint)msg=lostWeight?tr('선택한 파일이 변경되었습니다. 다시 선택하세요.','The file has changed. Select it again.'):tr('체크포인트 파일을 선택하세요.','Select a checkpoint file.');
  else if(mb&&!data.tasks.length)msg=tr('Matbench 과제를 한 개 이상 선택하세요.','Select at least one Matbench task.');
  else if(!valid(data.limit,scope==='preview'?96:scope==='sample'?256962:256963))msg=tr('표시된 범위 내에서 물질 수를 입력하세요.','Enter a material count within the range shown.');
  else if(!valid(data.steps,10000))msg=tr('평가 횟수를 확인하세요.','Check the number of evaluations.');
  else if(md&&(!valid(data.md_steps,1000000)||!(data.dt_fs>0&&data.dt_fs<=10000)))msg=tr('MD 스텝 수와 시간 간격을 확인하세요.','Check the MD step count and time step.');
  return {data,msg,mb,wbm,md};
}
function fields(){
  const m=currentModel();if(!m)return;
  const {data:d,msg,mb,wbm,md}=getPlan();
  const files=m.checkpoints||[], f=files.find(x=>x.id===d.checkpoint);
  const dir=m.checkpoint_dir?m.checkpoint_dir+'/':'';
  $('weightMeta').textContent=extra.demo?tr('예제 체크포인트','Example checkpoint'):!studio?tr('설치 후 예제 생성 명령으로 준비할 수 있습니다.','Run the example setup command after installation.'):
    f?[(f.size>=1048576?fixed(f.size/1048576,2)+' MiB':fixed(f.size/1024,1)+' KiB'),new Date(f.mtime*1000).toLocaleString(tr('ko-KR','en-US'))+tr(' 수정',' (modified)'),dir?config.checkpoint_root+'/'+dir:tr('서버에 저장됨','Saved on the server')].join('　'):
    (dir?config.checkpoint_root+'/'+dir:tr('등록된 폴더','Registered folder'))+tr('에 파일을 넣으면 5초 안에 목록에 표시돼요.',' — new files appear within 5 seconds.');
  $('pickTasks').hidden=!mb;$('pickCrystal').hidden=!wbm;$('mdValues').hidden=!md;
  $('mdLabel').innerHTML=md&&d.md_steps>0&&d.dt_fs>0?
    tr(`각 셀에서 ${physical(d.md_steps*d.dt_fs)} 동안의 움직임을 계산해요. 처음 10스텝은 예열로 제외해요.`,
       `Simulated time per cell: ${physical(d.md_steps*d.dt_fs)}. Timing excludes 10 warm-up steps.`):'';
  $('nChosen').textContent=number(d.tasks.length)+' / '+(m.tasks?.length??config.tasks.length)+tr('개','');
  $('addSDK').hidden=!(m.preset&&(!studio||!m.installed));
  $('sdkCmd').textContent=m.preset?'python -m pip install -e ".[all,'+m.preset+']"':'';
  const official=d.wbm_scope!=='preview',full=d.wbm_scope==='full';
  const unsupported=m.preset&&($('wbmScope').value==='preview'||!['mace_mpa','mattersim_5m'].includes(m.id))||
    m.id==='chgnet_probe'&&f?.name==='chgnet-r2scan.safetensors';
  // The calculator determines energy compatibility for uploaded weights and registered modules.
  const conditional=!m.preset&&!['chgnet','both'].includes(m.id);
  const allDiscovery=d.discovery_tasks==='all';
  const hint=[];
  if(unsupported)hint.push(tr('이 모델은 에너지 기준이 달라 WBM에서 구조 최적화만 평가해요.','This model uses a different energy reference. WBM will only evaluate structure relaxation.'));
  else if(conditional&&m.id!=='chgnet_probe')hint.push(tr('에너지 기준이 맞는 모델에서 결정 안정성도 평가해요.','Models with a compatible energy reference also predict stability.'));
  if(allDiscovery&&!extra.demo)hint.push(official?tr('추가 과제 3개는 전체 기준 데이터를 받아 계산하므로 시간이 오래 걸려요.','The three additional tasks use the full reference datasets and can take a long time.'):tr('추가 과제 3개도 작은 예제로 실행해요.','The three additional tasks also use small examples.'));
  $('discHint').textContent=hint.join(' ');
  $('discHint').hidden=!hint.length;
  $('scopeHint').hidden=!!extra.demo;
  $('scopeHint').textContent=full?tr('처음 실행하면 WBM 데이터를 다운로드해요.','Studio downloads the WBM data on the first run.'):
    official?tr('물질 수가 같으면 매번 같은 표본으로 평가해요.','The same sample size always gives the same materials.'):tr('산화물 예제로 구조가 어떻게 변하는지 확인할 수 있어요.','Follow the structures as the oxides relax.');
  $('rankSource').hidden=!full||unsupported;
  $('methodNote').textContent=official?tr('최대 힘이 ','Stop when the maximum force falls below ')+(m.id==='mattersim_5m'?'0.02':'0.05')+tr(' eV/Å 미만이면 멈춰요',' eV/Å'):tr('초기 구조 평가도 포함해요','Includes the initial structure');
  $('modelTag').textContent=benchmarkLabel(m);
  $('selectedModel').textContent=(m.id==='chgnet_probe'&&f?.name==='chgnet-0.3.0.safetensors')?'CHGNet 0.3.0':friendly(m);
  const captions={
    chgnet_probe:tr('Discovery는 에너지와 힘, 응력을 계산해요. Matbench는 과제별 예측기를 따로 학습해요.','Discovery computes energies, forces and stresses. Matbench trains a separate predictor for each task.'),
    composition:tr('원소별 특징을 고정하고 과제와 폴드마다 새 예측기를 학습합니다. 입력은 원소 비율입니다.','Train a new predictor for each task and fold using atomic fractions and fixed element features.'),
    both:tr('물성 예측은 ExtraTrees, 구조 최적화와 MD는 CHGNet을 사용합니다. 장치 선택은 CHGNet에 적용됩니다.','ExtraTrees predicts properties. CHGNet handles relaxation and MD on the selected device.'),
    baseline:tr('원소별 원자 비율로 다섯 폴드에서 ExtraTrees를 각각 학습합니다.','Train ExtraTrees on atomic fractions for each of the five folds.'),
    chgnet:tr('내장 CHGNet 0.3.0 가중치로 구조를 최적화합니다.','Relax structures with the built-in CHGNet 0.3.0 weights.')
  };
  $('modelCaption').textContent=m.preset?tr('처음 실행하면 모델 가중치를 서버에 다운로드해요.','Studio downloads weights to the server on the first run.'):captions[m.id]||tr('서버에 등록한 Python 모듈로 지원 과제를 평가합니다.','Run supported tasks with the Python module registered on the server.');
  const plan=[];
  $('planModel').textContent=(f?.name||(isEnglish()?friendly(m):m.label)).replaceAll('\u00b7',' ').replace(/\.safetensors$|\.json$/,'');
  $('planDevice').textContent=d.device.toUpperCase();
  if(wbm)plan.push([scopeNames[d.wbm_scope],number(d.limit)+tr('개, 구조당 ',d.limit===1?' material, ':' materials, ')+
    (official?tr('최대 500스텝','up to 500 steps each'):number(d.steps)+tr('회',' evaluations each'))]);
  if(allDiscovery)plan.push([tr('Discovery 추가 과제','Additional Discovery tasks'),official?tr('포논과 열전도도, 분자동역학, 이원자 분자','Phonons and thermal conductivity, MD, diatomic molecules'):tr('MgO 열전도도, 구리 분자동역학, 이원자 분자 3종','MgO thermal conductivity, copper MD, three diatomics')]);
  if(mb)plan.push(['Matbench v0.1',number(d.tasks.length)+tr('개 과제, ',d.tasks.length===1?' task, ':' tasks, ')+number(d.tasks.length*5)+tr('개 폴드',' folds')]);
  if(md)plan.push([tr('MD 계산 속도 측정','Measure MD speed'),tr('10원자 셀과 80원자 셀에서 각각 ','')+number(d.md_steps)+tr('스텝',' steps each for the 10- and 80-atom cells')]);
  if(wbm||mb)plan.push(extra.demo?[tr('저장된 예제 열기','Open saved example'),tr('선택한 모델이나 평가 범위가 예제와 다를 수 있어요.','The saved example may use a different model or scope.')]:[tr('결과 확인 및 저장','Review and save results'),tr('점수와 실행 기록, 리포트','Scores, run logs and report')]);
  $('planList').innerHTML=plan.map(([a,b],i)=>`<li><span>${i+1}</span><div><b>${esc(a)}</b><small>${esc(b)}</small></div></li>`).join('');
  $('formHint').textContent=msg;
  $('formHint').classList.toggle('awaitingSuite',!mb&&!wbm);
  const running=!!config.runs?.some(r=>r.status==='running');
  $('launch').disabled=!!msg||busyLaunch||importing||running;
  if(studio)syncImportControls();
  $('launch').textContent=studio?(running?tr('기존 작업 진행 중','Another run is in progress'):busyLaunch?tr('시작하는 중…','Starting…'):extra.demo?tr('예제 결과 열기  →','Open example results  →'):full?tr('전체 256,963개 평가 시작 →','Evaluate all 256,963 materials →'):tr('평가 시작  →','Start evaluation  →')):tr('실행 명령 복사','Copy command');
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
  describeScope();
}
function describeScope(){
  const preview=$('wbmScope').value==='preview',all=$('wbmScope').value==='full';
  $('stepName').textContent=preview?tr('구조당 평가 횟수','Evaluations per structure'):tr('최대 최적화 스텝','Max relaxation steps');
  $('countRange').textContent=all?tr('WBM 전체 물질','All WBM materials'):tr('1개부터 ','1 to ')+number(+$('nWBM').max)+tr('개까지',' materials');
  $('presets').innerHTML=(all?[]:preview?[3,12,48,96]:[1,96,1000,10000,256962]).map(x=>'<button data-count="'+x+'">'+number(x)+'</button>').join('');
}
function drawStudio(){
  const models=config.models;
  const first=models.find(m=>m.id==='chgnet_probe'&&!m.disabled_reason&&m.checkpoints?.some(f=>f.name==='chgnet-0.3.0.safetensors'))||
    models.find(m=>!m.disabled_reason&&m.checkpoints?.length)||models.find(m=>m.id==='chgnet')||models.find(m=>!m.disabled_reason);
  const section=(name,set)=>set.length?`<optgroup label="${name}">${set.map(m=>`<option value="${esc(m.id)}" ${m.disabled_reason||studio&&m.preset&&!m.installed?'disabled':''}>${esc(m.disabled_reason?friendly(m)+tr(' (미지원)',' (unsupported)'):modelTitle(m))}</option>`).join('')}</optgroup>`:'';
  const rest=models.filter(m=>m!==first&&m.id!=='both'&&!(first.id==='chgnet_probe'&&m.id==='chgnet'));
  const taskCaption=k=>{
    const t=mbTarget(k),id=k.replace(/^matbench_/,'');
    return esc(t?.label||k)+'<small>'+esc(t?t.source+' / '+id:id)+'</small>';
  };
  const options=()=>section(tr('기본 모델','Default model'),[first])+section(tr('Matbench 전용','Matbench only'),rest.filter(m=>m.suites.length===1&&m.suites.includes('matbench')))+
      section(tr('Discovery 전용','Discovery only'),rest.filter(m=>m.suites.length===1&&m.suites.includes('discovery')))+
      section(tr('등록한 모델','Registered models'),rest.filter(m=>m.suites.length!==1));
  $('studio').innerHTML=`<div class="heading studioHead"><div><h1>${studio?'<span data-en="New experiment">새 실험</span>':'<span data-en="Run settings">실행 설정</span>'}</h1>
     ${extra.demo?'<p class="muted" data-en="The demo opens saved results without running a new calculation.">데모에서는 새로 계산하지 않고 저장된 예제를 열어요.</p>':studio?'':'<p class="muted" data-en="Choose your settings to generate a server command.">설정을 고르면 서버에서 실행할 명령을 만들 수 있어요.</p>'}</div>
     ${studio?'<button class="btn" id="historyJump" data-en="↺ Previous runs">↺ 이전 실행 보기 <b id="runsTotal"></b></button>':''}</div>
   <div class="launchGrid"><div>
   <section class="card pad setupCard">
   <div class="line"><h2 data-en="Model">모델</h2><div class="fileTools">${studio?'<button class="jump" id="rescan" data-en="Refresh ↻">새로고침 ↻</button>':''}<button class="jump" id="changeModel" aria-expanded="false" data-en="Other models ▾">다른 모델 보기 ▾</button></div></div>
   <div class="selectGrid"><div class="modelBox"><b id="selectedModel"></b><span class="pill" id="modelTag"></span>
   <select id="model" hidden aria-label="다른 모델 선택" data-en-label="Choose another model">${options()}</select></div>
   <label><span data-en="Device">장치<span class="fixedTag" id="deviceLock" hidden data-en="Fixed">고정</span></span><select id="device"></select></label></div>
   <div id="weights"><div class="line"><label for="checkpoint" data-en="Checkpoint">체크포인트</label><span id="fileCount"></span></div>
    <select id="checkpoint"></select><small id="weightMeta"></small></div>
   <p class="muted" id="modelCaption"></p>
    ${studio?`<input type="file" accept=".safetensors,.json,.pt" id="weightFile" hidden>
    <div class="weightInputs">
    <button type="button" id="dropZone"><b data-en="Drop a checkpoint here or">체크포인트를 여기에 놓거나 <u data-en="choose a file">파일을 선택하세요</u></b>
      <small data-en="CHGNet .safetensors, element embeddings .json, storage only .pt">CHGNet .safetensors, 원소 임베딩 .json, 보관용 .pt</small></button>
    <div role="status" id="dropStatus"></div>
    <div id="importBox">
      <div class="fileTools"><input id="sourceURL" aria-label="Hugging Face 또는 GitHub 주소" data-en-label="Hugging Face or GitHub URL" type="url" autocomplete="off" maxlength="2048" spellcheck="false" placeholder="Hugging Face 링크 입력" data-en-placeholder="Paste a Hugging Face link" aria-describedby="importStatus">
      <button class="btn" type="button" id="addWeight" disabled data-en="Import">가져오기</button></div>
      <div id="repoFiles" hidden><label for="repoFile" data-en="File to import">가져올 파일</label><select id="repoFile"></select></div>
      <div role="status" id="importStatus"></div>
      <div id="recentLinks"></div>
    </div></div>`:''}
   <div id="addSDK" hidden><code id="sdkCmd" class="setup"></code><small data-en="Install MACE and MatterSim in separate environments, then restart Studio.">MACE와 MatterSim을 함께 쓸 때는 각각 별도 가상환경에 설치하세요. 준비 후 Studio를 다시 시작하세요.</small></div>
   </section>
   <section class="card pad setupCard">
   <div class="line"><h2 data-en="Benchmarks">평가 범위</h2><small id="suiteHint" data-en="You can select both benchmarks.">두 벤치마크를 함께 선택할 수 있어요.</small></div>
   <div id="chooseSuites">
   <section class="suiteCard">
    <label class="suiteToggle"><input id="enableWBM" type="checkbox" autocomplete="off" aria-controls="pickCrystal">
     <span><span id="discoveryTitle">Matbench Discovery</span><small id="benchWBM"></small></span></label>
    <div class="suiteOptions" id="pickCrystal" role="group" aria-labelledby="discoveryTitle" hidden>
    <fieldset class="discSelect" aria-describedby="discoveryTasks"><legend data-en="Discovery tasks">Discovery 과제 선택</legend>
    <p id="discoveryTasks" data-en="By default, only the two tasks that use WBM data run. Choose All tasks to run all five.">기본으로는 5개 과제 중 WBM 데이터를 쓰는 2개만 실행해요. 전체 과제를 선택하면 5개를 모두 실행해요.</p>
    <div>
      <label><input type="radio" id="discoveryWBM" name="discoverySet" checked><span data-en="WBM only (2 tasks)">WBM만 (기본 2개)<small data-en="Crystal stability and structure relaxation">결정 안정성과 구조 최적화</small></span></label>
      <label><input type="radio" id="discoveryAll" name="discoverySet"><span data-en="All tasks (5)">전체 과제 (5개)<small data-en="Adds diatomics, molecular dynamics, and phonons and thermal conductivity">WBM 2개에 이원자 분자, 분자동역학, 포논과 열전도도 추가</small></span></label>
    </div><p id="discHint" hidden></p></fieldset>
    <div class="line"><h3 data-en="WBM scope">WBM 평가 범위</h3><select id="wbmScope" aria-label="WBM 평가 범위" data-en-label="WBM scope"><option value="full" data-en="Full set (256,963)">전체 (256,963개)</option><option value="sample" data-en="Custom sample">일부 직접 지정</option><option value="preview" data-en="Oxide example (1–96)">산화물 예제 (1~96개)</option></select></div>
    <div class="wbmInputs"><label><span data-en="Materials">물질 수<span class="fixedTag" id="numberLock" hidden data-en="Fixed">고정</span></span><input type="number" inputmode="numeric" id="nWBM"><small id="countRange"></small></label>
    <label><span><span id="stepName"></span><span class="fixedTag" id="stepLock" hidden data-en="Fixed">고정</span></span><input type="number" min="1" max="10000" inputmode="numeric" id="nSteps"><small id="methodNote"></small></label></div>
    <div id="presets"></div>
    <p class="muted" id="scopeHint"></p>
    <p class="rankNote" id="rankSource" hidden><a href="https://matbench-discovery.materialsproject.org/?sort=-F1" target="_blank" rel="noopener noreferrer" data-en="Official F1 leaderboard ↗">공식 F1 표 ↗</a> <span data-en="(215,488 unique prototypes, force models)">(고유 원형 215,488개, 힘 예측 모델)</span></p>
    <div class="mdOption">
     <label><input type="checkbox" id="timeMD" aria-controls="mdValues" aria-describedby="mdHelp"><span data-en="Measure MD speed">분자동역학(MD) 계산 속도 측정</span></label>
     <p id="mdHelp" data-en="Measure the wall time for one molecular dynamics step. Compare a 10-atom Yb₂CrSbO₆ cell with an 80-atom cell made by repeating it 2 × 2 × 2 times.">모델이 원자의 움직임을 한 스텝 계산하는 데 실제로 걸린 시간을 재요. 원자 10개가 든 Yb₂CrSbO₆ 기본 셀과 이를 2×2×2로 반복한 80원자 셀을 비교해요.</p>
     <div id="mdValues" hidden><div class="inputs"><label data-en="Steps per cell">셀별 MD 스텝<input type="number" id="nMD" value="60" min="1"></label><label data-en="Time step Δt">시간 간격 Δt<input type="number" min="0.001" step="any" value="1" id="dtMD">fs</label></div><div class="muted" id="mdLabel"></div></div>
    </div>
    </div>
   </section>
   <section class="suiteCard">
    <label class="suiteToggle"><input id="enableMB" type="checkbox" autocomplete="off" aria-controls="pickTasks">
     <span><span id="matbenchTitle">Matbench</span><small id="benchMB"></small></span></label>
    <div class="suiteOptions" id="pickTasks" role="group" aria-labelledby="matbenchTitle" hidden>
     <div class="line"><h3 data-en="Matbench tasks">Matbench 과제 선택 <small id="nChosen"></small></h3><button id="allTasks" class="jump" data-en="Select all / clear">전체 선택 / 해제</button></div>
     <p class="muted"><span data-en="Each task uses the five official folds.">과제마다 공식 5개 폴드를 사용해요.</span>${extra.demo?'':' <span data-en="Studio downloads data for the selected tasks on the first run.">처음 실행하면 선택한 과제의 데이터를 다운로드해요.</span>'}</p>
     <div id="taskSet">${config.tasks.map(k=>{
       return `<label><input type="checkbox" value="${esc(k)}"><span>${taskCaption(k)}</span></label>`;
     }).join('')}</div>
    </div>
   </section>
   </div></section>
   <details class="quickHelp"><summary>${studio?'<span data-en="Connect a checkpoint">내 체크포인트 연결하기</span>':'<span data-en="Start on the server">서버에서 시작하기</span>'}</summary>
    <p data-en="Register a loader once per model family. Studio checks the folder for new files every five seconds.">설치 후 모델 계열별로 한 번만 로더를 등록하세요. 같은 폴더에 추가한 파일은 5초마다 확인합니다.</p>
    <code class="setup">python -m pip install -e ".[all]"<br>python start.py</code>
   </details></div>
   <aside><section class="card planPanel">
    <div class="planCover">
    <svg aria-hidden="true" viewBox="0 0 173 128" fill="none"><g stroke="#77cfbc" stroke-width=".9">
    <path d="M10 60 50 37 90 60 90 106 50 129 10 106Z M50 83 90 60M50 83 10 60M50 83v46M50 37V-9L90-32 130-9V37L90 60M50 37 90 14 130 37M90 14V-32 M90 60 130 37 170 60 170 106 130 129 90 106 M90 60 130 83 170 60M130 83v46"/></g><g fill="#a9edd8"><circle cx="50" cy="37" r="3"/><circle cx="90" cy="60" r="4"/><circle cx="90" cy="14" r="3"/><circle cx="130" cy="37" r="3"/><circle cx="130" cy="83" r="4"/><circle cx="90" cy="106" r="3"/><circle cx="50" cy="83" r="3"/></g></svg>
    <div>${studio?'<span data-en="Run summary">실행 요약</span>':'<span data-en="Settings preview">설정 미리보기</span>'}<span id="planDevice"></span></div><strong id="planModel"></strong></div>
   <div class="pad"><ol id="planList"></ol>
   ${studio?'':'<code class="setup" id="commandText"></code>'}
   <div id="formHint" role="status"></div><div id="launchError" role="alert" class="bad"></div><button id="launch" class="btn primary" aria-describedby="formHint" disabled></button></div></section>
   ${studio?`<section class="card pad recent" id="recentRuns" tabindex="-1"><div class="line"><h2 data-en="Previous runs">이전 실행</h2><button class="jump" id="reload" data-en="Refresh">새로고침</button></div><div id="myRuns"></div></section>
      <dialog id="removeDialog"><h2 data-en="Delete this run?">실행 기록을 삭제할까요?</h2><p id="removeName"></p>
        ${extra.demo?'<p data-en="This only hides the example. Reload the page to restore it.">예제 목록에서만 사라집니다. 새로고침하면 복원됩니다.</p>':'<p data-en="This permanently deletes the report and result files from the server. Checkpoints are kept.">선택한 실행의 리포트와 결과 파일이 서버에서 삭제됩니다. 체크포인트는 유지됩니다. 이 작업은 되돌릴 수 없습니다.</p>'}
        <div id="removeError" class="bad" role="alert"></div><div class="flex"><button class="btn" autofocus id="keepRun" data-en="Cancel">취소</button><button class="btn" id="removeRun" data-en="Delete">삭제</button></div></dialog>`:''}
   </aside></div>`;
  bindLanguage($('studio'));
  $('model').value=first.id;
  $('changeModel').onclick=()=>{
    const select=$('model');
    select.hidden=!select.hidden;
    $('changeModel').textContent=select.hidden?tr('다른 모델 보기 ▾','Other models ▾'):tr('목록 닫기 ▴','Close list ▴');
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
      try{await navigator.clipboard.writeText($('commandText').textContent);$('launch').textContent=tr('복사 완료','Copied')}
      catch(e){
        const range=document.createRange();range.selectNodeContents($('commandText'));
        const sel=window.getSelection();sel.removeAllRanges();sel.addRange(range);
        $('launch').textContent=tr('선택된 명령을 Ctrl+C 또는 ⌘C로 복사하세요','Press Ctrl+C or ⌘C to copy');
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
  suiteOptions();
  let initial=true;
  onLanguageChange(()=>{
    if(!initial){
      // Update captions without resetting choices, triggering a run or fetching models.
      const select=$('model'),selected=select.value;
      select.innerHTML=options();select.value=selected;
      $('changeModel').textContent=select.hidden?tr('다른 모델 보기 ▾','Other models ▾'):tr('목록 닫기 ▴','Close list ▴');
      for(const input of $('taskSet').querySelectorAll('input')){
        input.nextElementSibling.innerHTML=taskCaption(input.value);
      }
      if(!studio)$('studioTab').textContent=tr('실행 설정','Run settings');
      describeScope();
      describeBenchmarks(currentModel());
      describeFiles(currentModel().checkpoints||[]);
      lastHistory='';
    }
    initial=false;
    updateStudio();
  });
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
  $('studioTab').hidden=false;$('studioTab').textContent=tr('실행 설정','Run settings');drawStudio();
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
  function hint(issue,context=tr('가져오기 전 확인','Before importing')){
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
      status.textContent=tr('모델이나 파일의 전체 주소를 입력하세요.','Enter the full URL of the model or file.');
    }
  }
  function renderLinks(){
    const box=$('recentLinks');
    box.replaceChildren();
    if(!history.entries.length)return;
    const title=document.createElement('h3');title.textContent=tr('최근 링크','Recent links');box.append(title);
    for(const {url,id} of history.entries){
      const row=document.createElement('div');row.className='recentLink';
      const open=document.createElement('button'),remove=document.createElement('button');
      open.type=remove.type='button';open.title=url;
      open.textContent=url.replace(/^https:\/\/(?:huggingface\.co\/)?/,'');
      open.onclick=()=>{
        if(importing||busyLaunch)return;
        reset();input.value=url;checkLink(true);input.focus();
        const model=id&&config.models.find(m=>m.checkpoints?.some(f=>f.id===id));
        if(model&&chooseWeight(model.id,id))status.textContent=tr('서버에 저장된 체크포인트를 선택했어요.','Selected the checkpoint saved on the server.');
      };
      remove.textContent='×';remove.title=tr('링크 기록 삭제','Remove link');
      remove.setAttribute('aria-label',open.textContent+tr(' 링크 기록 삭제',' · Remove link'));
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
      status.textContent=tr('미리보기에는 링크만 남아요. 파일을 받으려면 Studio에서 같은 주소를 입력하세요.','The demo saves the link only. Paste it in Studio to download the file.');
      return;
    }
    importBusy(true);
    try{
      let file=source;
      if(source.repo){
        if(!select.options.length){
          showWait(status,tr('모델 파일 검색 중','Looking for model files'));
          const {files}=await callAPI('list-checkpoints',{url:source.url});
          if(!files.length){hint('file_type',tr('서버에서 확인한 결과','Server response'));return}
          for(const item of files)select.add(new Option(item.name,item.url));
          if(files.length>1){
            $('repoFiles').hidden=false;
            status.textContent=tr('파일을 하나 고르고 가져오기를 눌러 주세요.','Choose a file and click Import.');return;
          }
        }
        file=parseCheckpointLink(select.value);
      }
      if(file.issue){hint(file.issue,tr('서버에서 확인한 결과','Server response'));return}
      const {family,url}=file;
      if(!family||!config.models.some(m=>m.id===family&&m.can_import&&!m.disabled_reason)){hint('file_type');return}
      showWait(status,tr('파일 다운로드 및 형식 확인 중','Downloading and checking the file'));
      const entry=await callAPI('import-checkpoint',{model:family,url});
      const selected=await refreshWeight(family,entry.id);
      history.remember(source.url,entry.id);renderLinks();
      input.value='';reset();storedFile(status,entry,family,selected);
    }catch(error){status.className='bad';showIssue(status,error,tr('가져오기 실패','Import failed'))}
    finally{importBusy(false);if(!$('repoFiles').hidden)select.focus()}
  };
  onLanguageChange(renderLinks);
}
