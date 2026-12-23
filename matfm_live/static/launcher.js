// Static reports generate commands only. Studio reads a server-side model registry.
'use strict';
let importing=false, busyLaunch=false, readCount=0, lastHistory='', modelOptions='', activeFamily='';
const selectedTasks=()=>Array.from($('taskSet').querySelectorAll('input:checked:not(:disabled)')).map(b=>b.value);
// Registry IDs never contain ':'. Keep the exact checkpoint revision in the selection.
const modelKey=(m,f)=>f?m.id+':'+f.id:m.id;
const selectedRevision=()=>$('model').value.split(':')[1];
function currentModel(){
  const id=$('model').value.split(':')[0];
  return config.models.find(m=>m.id===id);
}
const executionDevice=m=>m.devices?.includes('cuda')?'cuda':'cpu';
const scopeNames={
  get full(){return tr('WBM 전체','Full WBM')},
  get sample(){return tr('WBM 표본','WBM sample')},
  get preview(){return tr('산화물 예제','Oxide example')}
};
const benchmarkLabel = m => m.suites.length>1?tr('두 벤치마크','Both benchmarks'):m.suites[0]==='discovery'?tr('Discovery 전용','Discovery only'):tr('Matbench 전용','Matbench only');
const friendly = m => ({chgnet_probe:'CHGNet',chgnet:'CHGNet 0.3.0',composition:tr('원소 임베딩','Element embeddings'),our_model:tr('사용자 모듈 예제','Custom module example')})[m?.id]||m?.label?.replace(/\s*\u00b7\s*/g,' ')||'';
const modelTitle = m => friendly(m)+(m.preset&&studio&&!m.installed?tr(' (설치 필요)',' (installation required)'):'');
function historyLabel(r){
  const m=config.models.find(m=>m.id===r.model);
  const title=r.checkpoint==='chgnet-0.3.0.safetensors'?'CHGNet 0.3.0':r.checkpoint||friendly(m)||r.model;
  const parts=[];
  if(r.discovery_tasks==='all')parts.push(tr('Discovery 전체 과제','All Discovery tasks'));
  if(r.limit)parts.push((scopeNames[r.wbm_scope]||'WBM')+' '+number(r.limit)+tr('개',''));
  if(r.tasks?.length)parts.push(r.tasks.length===1?(labels[r.tasks[0].replace(/^matbench_/,'')]||r.tasks[0]):'Matbench '+r.tasks.length+tr('개 과제',' tasks'));
  const stamp=runStamp(r.created);
  const legacy=/^(\d{8})-(\d\d)(\d\d)\d\d-[a-f0-9]{12}$/.exec(r.id);
  const date=stamp?stamp+' KST':legacy?legacy[1]+'_'+legacy[2]+'h'+legacy[3]+tr('m (서버 시각)','m (server time)'):'';
  return {title,description:parts.join(', '),date};
}
let stoppingID='';
function stoppableRun(){
  if(!studio||extra.demo)return;
  return config?.runs?.find(r=>r.status==='running'&&(view==='studio'||r.id===runID));
}
function updateStopControl(){
  const button=$('stopRun'),run=stoppableRun();
  button.hidden=!run;
  if(!run)return;
  button.disabled=!!run.stopping||stoppingID===run.id;
  button.textContent=button.disabled?tr('중지 중…','Stopping…'):tr('실행 중지','Stop run');
}
async function requestStop(){
  const run=stoppableRun();
  if(!run||run.stopping||stoppingID)return;
  if(!window.confirm(tr('평가를 중지할까요? 지금까지 저장한 결과는 ‘이전 실행’에서 볼 수 있어요.',
                        'Stop the evaluation? You can still view saved results in Previous runs.')))return;
  stoppingID=run.id;
  updateStopControl();
  try{
    await callAPI('stop-run',{id:run.id});
    run.stopping=true;
    await getConfig();
  }catch(e){
    await getConfig();
    if(stoppableRun()?.id===run.id){
      showIssue($('message'),e);
      $('message').hidden=false;
    }
  }finally{
    stoppingID='';
    updateStopControl();
  }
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
        ${r.status!=='running'?'<button class="deleteRun" data-delete="'+esc(r.id)+'" aria-label="'+esc(date||title)+' '+(extra.demo?tr('예제 숨기기','Hide example'):tr('실행 기록 삭제','Delete run'))+'">'+(extra.demo?tr('숨기기','Hide'):tr('삭제','Delete'))+'</button>':''}</div>`;
    }).join('')||'<p class="muted emptyHistory">'+(extra.demo?tr('페이지를 새로고침하면 숨긴 예제가 다시 보여요.','Reload the page to show hidden examples.'):tr('평가를 시작하면 여기에 실행 기록이 보여요.','Your runs will appear here when you start an evaluation.'))+'</p>';
    lastHistory=history;
  }
  renderModels();fields();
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
      if(r.deleted!==id)throw Error(tr('이전 실행 목록을 새로고침해 주세요.','Refresh the list of previous runs.'));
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
      else reject(Object.assign(Error(entry?.error||tr('파일이 저장됐는지 확인할 수 없어요. 모델 목록을 새로고침해 주세요.','Could not confirm the file was saved. Refresh the model list.')),{issue:entry?.issue}));
    };
    req.send(file);
  });
}
function storedFile(status,entry,family,selected){
  const dir=entry.stored_only?'uploads':config.models.find(m=>m.id===family)?.checkpoint_dir;
  const path=[config.checkpoint_root,dir,entry.name].filter(Boolean).join('/');
  const note=entry.stored_only?
    tr('이 파일은 보관만 해요. 평가하려면 ','This file is stored only. To evaluate it, ')+
    '<a href="https://github.com/ssmjun/mateval-live/blob/'+tr('main','english')+'/docs/model-setup.md" target="_blank" rel="noopener noreferrer">'+tr('모델을 연결해 주세요 ↗','connect your model ↗')+'</a>':
    selected?tr('이 체크포인트를 선택했어요. 다음부터는 모델 목록에서 고르세요.','Checkpoint selected. Next time, choose it from the model list.'):tr('모델 목록을 새로고침한 뒤 저장한 파일을 선택해 주세요.','Refresh the model list and select the saved file.');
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
  if(!file.size){status.textContent=tr('파일이 비어 있어요. 다른 파일을 선택해 주세요.','This file is empty. Choose a different file.');return}
  if(file.size>max*1048576){status.textContent=tr(`${max} MiB 이하인 파일을 선택해 주세요.`,`Choose a file of ${max} MiB or less.`);return}
  if(extra.demo){status.textContent=tr('데모에서는 파일을 올릴 수 없어요. Studio에서 추가해 주세요.','The demo does not upload files. Add the file in Studio.');return}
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
    else $('dropStatus').textContent=tr('파일을 하나씩 올려 주세요.','Upload one file at a time.');
  };
}
function choiceLabel(m,f){
  if(!f)return modelTitle(m);
  if(m.id==='chgnet_probe'){
    if(f.name==='chgnet-0.3.0.safetensors')return 'CHGNet 0.3.0';
    if(f.name==='chgnet-r2scan.safetensors')return 'CHGNet r²SCAN';
  }
  return friendly(m)+' ('+f.name+')';
}
function renderModels(selected=$('model').value){
  const models=config.models;
  const probe=models.find(m=>m.id==='chgnet_probe'&&!m.disabled_reason);
  const stock=probe?.checkpoints?.find(f=>f.name==='chgnet-0.3.0.safetensors');
  const first=stock?probe:models.find(m=>!m.disabled_reason&&m.checkpoints?.length)||
    models.find(m=>m.id==='chgnet')||models.find(m=>!m.disabled_reason);
  if(!selected)selected=modelKey(first,stock||first.checkpoints?.[0]);
  const groups=new Map();
  function add(group,value,label,disabled){
    if(!groups.has(group))groups.set(group,[]);
    groups.get(group).push(`<option value="${esc(value)}"${disabled?' disabled':''}>${esc(label)}</option>`);
  }
  for(const m of [first,...models.filter(m=>m!==first)]){
    if(m!==first&&(m.id==='both'||(stock&&m.id==='chgnet'&&selected!=='chgnet')))continue;
    const group=m.disabled_reason?tr('미지원','Unsupported'):benchmarkLabel(m);
    const disabled=m.disabled_reason||studio&&m.preset&&!m.installed;
    if(!m.requires_checkpoint){
      add(group,m.id,choiceLabel(m),disabled);
      continue;
    }
    const files=m.checkpoints||[];
    // Never silently switch to new weights, even if a file was replaced under the same name.
    if(selected.startsWith(m.id+':')&&!files.some(f=>modelKey(m,f)===selected)){
      add(group,selected,tr('모델을 다시 선택해 주세요','Reselect a model'),true);
    }
    if(!files.length)add(group,m.id,friendly(m)+tr(' (체크포인트 없음)',' (no checkpoint)'),true);
    for(const f of m===probe&&stock?[stock,...files.filter(f=>f!==stock)]:files){
      add(group,modelKey(m,f),choiceLabel(m,f),disabled);
    }
  }
  const html=Array.from(groups,([name,items])=>`<optgroup label="${esc(name)}">${items.join('')}</optgroup>`).join('');
  // Leave an open native menu alone when polling returns the same catalog.
  if(modelOptions!==html){
    $('model').innerHTML=html;
    modelOptions=html;
  }
  if($('model').value!==selected)$('model').value=selected;
}
function suiteOptions(){
  const m=currentModel();
  $('enableMB').disabled=!m.suites.includes('matbench');
  $('enableWBM').disabled=!m.suites.includes('discovery');
  // Only the user opts into a benchmark, even for a single-suite model.
  if($('enableWBM').disabled)$('enableWBM').checked=false;
  if($('enableMB').disabled)$('enableMB').checked=false;
  describeBenchmarks(m);
  activeFamily=m.id;
  const allowed=m.tasks??config.tasks;
  $('allTasks').disabled=!allowed.length;
  for(const b of $('taskSet').querySelectorAll('input')){
    b.disabled=!allowed.includes(b.value);
    b.checked=!b.disabled&&b.value==='matbench_steels';
  }
  if(!selectedTasks().length&&allowed.length)$('taskSet').querySelector('input:not(:disabled)').checked=true;
  fields();
}
function describeBenchmarks(m){
  $('suiteHint').hidden=$('enableWBM').disabled||$('enableMB').disabled;
  $('benchWBM').textContent=$('enableWBM').disabled?tr('지원하지 않음','Not supported'):tr('5개 과제 지원','5 tasks supported');
  $('benchMB').textContent=$('enableMB').disabled?tr('지원하지 않음','Not supported'):(m.tasks||config.tasks).length+tr('개 과제 지원',(m.tasks||config.tasks).length===1?' task supported':' tasks supported');
}
function getPlan(){
  const m=currentModel(),mb=$('enableMB').checked,wbm=$('enableWBM').checked;
  const suite=mb&&wbm?'auto':mb?'matbench':wbm?'discovery':'';
  const limit=wbm?+$('nWBM').value:1;
  // Matbench-only requests use the server's neutral WBM defaults.
  const scope=!wbm?'preview':limit===wbmTotal?'full':'sample';
  const md=wbm&&$('timeMD').checked;
  const data={model:m.id,suite,tasks:mb?selectedTasks():[],device:executionDevice(m),
    discovery_tasks:wbm&&$('discoveryAll').checked?'all':'wbm',wbm_scope:scope,limit,steps:wbm?500:1,
    md_steps:md?+$('nMD').value:0,dt_fs:md?+$('dtMD').value:1};
  if(m.requires_checkpoint){
    const revision=selectedRevision();
    if(m.checkpoints?.some(f=>f.id===revision))data.checkpoint=revision;
  }
  const valid=(n,max)=>Number.isInteger(n)&&n>=1&&n<=max;
  let msg='';
  if(!mb&&!wbm){
    msg=extra.demo?tr('예제를 보려면 ‘평가 범위’에서 벤치마크를 선택해 주세요.','Select a benchmark to open an example.'):
      studio?tr('실행하려면 ‘평가 범위’에서 벤치마크를 선택해 주세요.','Select a benchmark to start the evaluation.'):
      tr('명령을 만들려면 ‘평가 범위’에서 벤치마크를 선택해 주세요.','Select a benchmark to generate a command.');
  }else if(m.disabled_reason)msg=serverMessage(m.disabled_reason);
  else if(studio&&m.preset&&!m.installed)msg=tr('서버에 ','Connect the ')+(m.preset==='mace'?'MACE':'MatterSim')+tr(' 환경을 연결해 주세요.',' environment on the server.');
  else if(m.requires_checkpoint&&!data.checkpoint)msg=tr('체크포인트가 바뀌었어요. 모델을 다시 선택해 주세요.','The checkpoint changed. Select the model again.');
  else if(mb&&!data.tasks.length)msg=tr('Matbench 과제를 하나 이상 선택해 주세요.','Select at least one Matbench task.');
  else if(!valid(data.limit,wbmTotal))msg=tr(`물질 수는 1부터 ${number(wbmTotal)}까지 정수로 입력해 주세요.`,`Enter a whole number from 1 to ${number(wbmTotal)} for the material count.`);
  else if(md&&!valid(data.md_steps,1000000))msg=tr('셀별 MD 스텝은 1부터 1,000,000까지 정수로 입력해 주세요.','Enter 1 to 1,000,000 whole MD steps per cell.');
  else if(md&&!(data.dt_fs>0&&data.dt_fs<=10000))msg=tr('시간 간격은 0보다 크고 10,000 fs 이하인 값으로 입력해 주세요.','Enter a time step greater than 0 and at most 10,000 fs.');
  return {data,msg,mb,wbm,md};
}
function fields(){
  const m=currentModel();if(!m)return;
  const {data:d,msg,mb,wbm,md}=getPlan();
  const files=m.checkpoints||[], f=files.find(x=>x.id===d.checkpoint);
  const dir=m.checkpoint_dir?m.checkpoint_dir+'/':'';
  $('weightMeta').hidden=!m.requires_checkpoint;
  $('weightMeta').textContent=!m.requires_checkpoint?'':f?tr('체크포인트　','Checkpoint　')+f.name:
    tr('이전 체크포인트를 사용할 수 없어요.','The previous checkpoint is unavailable.');
  $('weightMeta').title=f&&studio&&!extra.demo?[
    f.size>=1048576?fixed(f.size/1048576,2)+' MiB':fixed(f.size/1024,1)+' KiB',
    new Date(f.mtime*1000).toLocaleString(tr('ko-KR','en-US')),config.checkpoint_root+'/'+dir
  ].join('\n'):'';
  $('pickTasks').hidden=!mb;$('pickCrystal').hidden=!wbm;$('mdValues').hidden=!md;
  $('mdLabel').innerHTML=md&&d.md_steps>0&&d.dt_fs>0?
    tr(`각 셀에서 ${physical(d.md_steps*d.dt_fs)} 동안 원자가 어떻게 움직이는지 계산해요. 처음 10스텝은 속도 측정에서 제외해요.`,
       `Each cell simulates ${physical(d.md_steps*d.dt_fs)} of atomic motion. Timing starts after 10 warm-up steps.`):'';
  $('nChosen').textContent=number(d.tasks.length)+' / '+(m.tasks?.length??config.tasks.length)+tr('개','');
  $('addSDK').hidden=!(m.preset&&(!studio||!m.installed));
  $('sdkCmd').textContent=m.preset?'python -m pip install -e ".[all,'+m.preset+']"':'';
  const full=d.wbm_scope==='full';
  for(const button of $('presets').querySelectorAll('button[data-count]')){
    button.setAttribute('aria-pressed',String(wbm&&+button.dataset.count===d.limit));
  }
  const unsupported=m.preset&&!['mace_mpa','mattersim_5m'].includes(m.id)||
    m.id==='chgnet_probe'&&f?.name==='chgnet-r2scan.safetensors';
  // The calculator determines energy compatibility for uploaded weights and registered modules.
  const conditional=!m.preset&&!['chgnet','both'].includes(m.id);
  const allDiscovery=d.discovery_tasks==='all';
  const hint=[];
  if(unsupported)hint.push(tr('이 모델은 에너지 기준이 달라 WBM에서 구조 최적화만 평가해요.','This model uses a different energy reference. WBM will only evaluate structure relaxation.'));
  else if(conditional&&m.id!=='chgnet_probe')hint.push(tr('모델의 에너지 기준이 WBM과 같으면 결정 안정성도 평가해요.','We also evaluate crystal stability when the model uses the WBM energy reference.'));
  if(allDiscovery&&!extra.demo)hint.push(tr('WBM 물질 수를 줄여도 나머지 3개 과제는 전체 데이터를 써서 오래 걸릴 수 있어요.','The other three tasks use their full datasets even if you reduce the WBM count. They can take a long time.'));
  $('discHint').textContent=hint.join(' ');
  $('discHint').hidden=!hint.length;
  $('scopeHint').hidden=!!extra.demo;
  $('scopeHint').textContent=full?tr('WBM 전체 평가는 오래 걸릴 수 있어요.','Evaluating the full WBM dataset can take a long time.'):
    tr('같은 수를 입력하면 매번 같은 물질을 평가해요.','The same count selects the same materials each time.');
  $('rankSource').hidden=!full||unsupported;
  $('methodNote').textContent=tr('최대 힘이 ','Stop when the maximum force falls below ')+(m.id==='mattersim_5m'?'0.02':'0.05')+tr(' eV/Å 미만이면 멈춰요.',' eV/Å.');
  $('modelTag').textContent=benchmarkLabel(m);
  $('device').textContent=d.device==='cuda'?'GPU (CUDA)':'CPU';
  const captions={
    chgnet_probe:tr('Discovery에서는 에너지와 힘, 응력을 계산해요. Matbench에서는 과제마다 예측기를 따로 학습해요.','Discovery computes energies, forces and stresses. Matbench trains a separate predictor for each task.'),
    composition:tr('원소별 특징은 그대로 두고 조성 비율을 입력으로 써요. 과제와 폴드마다 예측기를 새로 학습해요.','Each task and fold trains a new predictor using atomic fractions and fixed element features.'),
    both:tr('ExtraTrees는 CPU에서 물성을 예측하고 CHGNet은 GPU에서 구조 최적화와 MD를 실행해요.','ExtraTrees predicts properties on CPU. CHGNet runs relaxation and MD on GPU.'),
    baseline:tr('원소별 원자 비율을 바탕으로 5개 폴드에서 각각 ExtraTrees를 학습해요.','Train ExtraTrees on atomic fractions for each of the five folds.'),
    chgnet:tr('내장된 CHGNet 0.3.0 가중치로 구조를 최적화해요.','Relax structures with the built-in CHGNet 0.3.0 weights.')
  };
  $('modelCaption').textContent=m.preset?tr('처음 실행할 때 서버에서 모델 가중치를 내려받아요.','Studio downloads weights to the server on the first run.'):captions[m.id]||tr('서버에 등록한 Python 모듈로 선택한 과제를 평가해요.','Run the selected tasks with the Python module registered on the server.');
  const plan=[];
  $('planModel').textContent=choiceLabel(m,f);
  $('planDevice').textContent=$('device').textContent;
  if(wbm)plan.push([scopeNames[d.wbm_scope],tr('물질 ','')+number(d.limit)+tr('개, 구조당 ',d.limit===1?' material, ':' materials, ')+
    tr('최대 500스텝','up to 500 steps each')]);
  if(allDiscovery)plan.push([tr('Discovery 추가 과제','Additional Discovery tasks'),tr('포논과 열전도도, 분자동역학, 이원자 분자','Phonons and thermal conductivity, MD, diatomic molecules')]);
  if(mb)plan.push(['Matbench v0.1',number(d.tasks.length)+tr('개 과제, ',d.tasks.length===1?' task, ':' tasks, ')+number(d.tasks.length*5)+tr('개 폴드',' folds')]);
  if(md)plan.push([tr('MD 계산 속도 측정','Measure MD speed'),tr('10원자 셀과 80원자 셀에서 각각 ','')+number(d.md_steps)+tr('스텝',' steps each for the 10- and 80-atom cells')]);
  if(wbm||mb)plan.push(extra.demo?[tr('저장된 예제','Saved example'),tr('예제의 모델이나 평가 범위는 선택한 설정과 다를 수 있어요.','The saved example may use a different model or scope.')]:[tr('평가 결과','Evaluation results'),tr('점수와 실행 기록, 리포트를 저장해요.','Scores, run logs and the report are saved.')]);
  $('planList').innerHTML=plan.map(([a,b],i)=>`<li><span>${i+1}</span><div><b>${esc(a)}</b><small>${esc(b)}</small></div></li>`).join('');
  $('formHint').textContent=msg;
  $('formHint').classList.toggle('awaitingSuite',!mb&&!wbm);
  const running=!!config.runs?.some(r=>r.status==='running');
  $('launch').disabled=!!msg||busyLaunch||importing||running;
  if(studio)syncImportControls();
  $('launch').textContent=studio?(running?tr('다른 평가 실행 중','Another evaluation is running'):busyLaunch?tr('시작하는 중…','Starting…'):extra.demo?tr('예제 결과 열기  →','Open example results  →'):full?tr(`전체 ${number(wbmTotal)}개 평가 시작 →`,`Evaluate all ${number(wbmTotal)} materials →`):tr('평가 시작  →','Start evaluation  →')):tr('실행 명령 복사','Copy command');
  if(!studio){
    const args=['python -m matfm_live run --model',m.module||m.id,'--suite',d.suite];
    if(f)args.push('--checkpoint','checkpoints/'+dir+f.name);
    if(mb)args.push('--task',d.tasks.length===13?'all':d.tasks.join(','));
    if(wbm)args.push('--wbm-scope',d.wbm_scope,'--limit',d.limit,'--steps',d.steps);
    if(allDiscovery)args.push('--discovery-tasks','all');
    if(m.requires_checkpoint||wbm||d.device==='cuda')args.push('--device',d.device);
    if(md)args.push('--md-steps',d.md_steps,'--dt-fs',d.dt_fs);
    $('commandText').textContent=msg?'—':args.join(' ');
  }
}
function drawStudio(){
  const taskCaption=k=>{
    const t=mbTarget(k),id=k.replace(/^matbench_/,'');
    return esc(t?.label||k)+'<small>'+esc(t?t.source+' / '+id:id)+'</small>';
  };
  $('studio').innerHTML=`<div class="heading studioHead"><div><h1>${studio?'<span data-en="New experiment">새 실험</span>':'<span data-en="Run settings">실행 설정</span>'}</h1>
     ${extra.demo?'<p class="muted" data-en="The demo shows saved results only.">데모에서는 저장된 예제 결과만 볼 수 있어요.</p>':studio?'':'<p class="muted" data-en="Choose your settings to generate a server command.">설정을 고르면 서버에서 실행할 명령을 보여 드려요.</p>'}</div>
     ${studio?'<button class="btn" id="historyJump" data-en="↺ Previous runs">↺ 이전 실행 보기 <b id="runsTotal"></b></button>':''}</div>
   <div class="launchGrid"><div>
   <section class="card pad setupCard">
   <div class="modelHeader">
    <h2><label for="model" data-en="Model">모델</label></h2>
    <span class="pill" id="modelTag"></span><span class="pill" id="device"></span>
    ${studio?'<button class="jump" id="rescan" data-en="Refresh ↻">새로고침 ↻</button>':''}
   </div>
   <select id="model" aria-describedby="modelTag device weightMeta" autocomplete="off"></select>
   <small id="weightMeta" hidden></small>
   <p class="muted" id="modelCaption"></p>
    ${studio?`<details class="addCheckpoint"><summary data-en="Can’t find your model? Add a checkpoint here.">목록에 원하는 모델이 없나요? 여기서 체크포인트를 추가하세요</summary>
    ${extra.demo?'<p class="muted" data-en="To add a checkpoint, open Studio on your server.">체크포인트를 추가하려면 서버에서 Studio를 열어 주세요.</p>':''}
    <input type="file" accept=".safetensors,.json,.pt" id="weightFile" hidden>
    <div class="weightInputs">
    <button type="button" id="dropZone"><b data-en="Drop a checkpoint here or">체크포인트를 여기에 놓거나 <u data-en="choose a file">파일을 선택해 주세요</u></b>
      <small data-en="CHGNet uses .safetensors and element embeddings use .json. Files ending in .pt are for storage only.">CHGNet은 .safetensors, 원소 임베딩은 .json을 사용해요. .pt 파일은 보관만 할 수 있어요.</small></button>
    <div role="status" id="dropStatus"></div>
    <div id="importBox">
      <div class="fileTools"><input id="sourceURL" aria-label="Hugging Face 또는 GitHub 주소" data-en-label="Hugging Face or GitHub URL" type="url" autocomplete="off" maxlength="2048" spellcheck="false" placeholder="Hugging Face 또는 GitHub 공개 링크" data-en-placeholder="Public Hugging Face or GitHub link" aria-describedby="importStatus">
      <button class="btn" type="button" id="addWeight" disabled data-en="Import">가져오기</button></div>
      <div id="repoFiles" hidden><label for="repoFile" data-en="File to import">가져올 파일</label><select id="repoFile"></select></div>
      <div role="status" id="importStatus"></div>
      <div id="recentLinks"></div>
    </div></div></details>`:''}
   <div id="addSDK" hidden><code id="sdkCmd" class="setup"></code><small data-en="Install MACE and MatterSim in separate environments, then restart Studio.">MACE와 MatterSim은 서로 다른 가상환경에 설치한 뒤 Studio를 다시 시작해 주세요.</small></div>
   </section>
   <section class="card pad setupCard">
   <div class="line"><h2 data-en="Benchmarks">평가 범위</h2><small id="suiteHint" data-en="You can select both benchmarks.">두 벤치마크를 함께 선택할 수 있어요.</small></div>
   <div id="chooseSuites">
   <section class="suiteCard">
    <label class="suiteToggle"><input id="enableWBM" type="checkbox" autocomplete="off" aria-controls="pickCrystal">
     <span><span id="discoveryTitle">Matbench Discovery</span><small id="benchWBM"></small></span></label>
    <div class="suiteOptions" id="pickCrystal" role="group" aria-labelledby="discoveryTitle" hidden>
    <fieldset class="discSelect" aria-describedby="discoveryTasks"><legend data-en="Discovery tasks">Discovery 과제 선택</legend>
    <p id="discoveryTasks" data-en="The two WBM tasks run by default. Choose All tasks to run all five.">기본은 WBM 과제 2개예요. 5개를 모두 실행하려면 ‘전체 과제’를 선택하세요.</p>
    <div>
      <label><input type="radio" id="discoveryWBM" name="discoverySet" checked><span data-en="WBM only (2 tasks)">WBM만 (기본 2개)<small data-en="Crystal stability and structure relaxation">결정 안정성과 구조 최적화</small></span></label>
      <label><input type="radio" id="discoveryAll" name="discoverySet"><span data-en="All tasks (5)">전체 과제 (5개)<small data-en="Also evaluates diatomic molecules, molecular dynamics, and phonons and thermal conductivity.">이원자 분자, 분자동역학, 포논과 열전도도를 함께 평가해요.</small></span></label>
    </div><p id="discHint" hidden></p></fieldset>
    <h3 data-en="WBM scope">WBM 평가 범위</h3>
    <div class="wbmInputs"><label><span data-en="Materials">물질 수</span>
      <input type="number" inputmode="numeric" id="nWBM" min="1" max="${wbmTotal}" required aria-describedby="countRange">
      <small id="countRange" data-en="1 to ${number(wbmTotal)} materials">1개부터 ${number(wbmTotal)}개까지</small></label>
    <label><span data-en="Max relaxation steps">최대 최적화 스텝<span class="fixedTag" data-en="Fixed">고정</span></span>
      <input type="number" id="nSteps" value="500" readonly><small id="methodNote"></small></label></div>
    <div id="presets" role="group" aria-label="물질 수 빠른 선택" data-en-label="Material count presets">
      ${[1,96,1000,10000].map(n=>`<button type="button" data-count="${n}">${number(n)}</button>`).join('')}
      <button type="button" data-count="${wbmTotal}" data-en="${number(wbmTotal)} (Full dataset)">${number(wbmTotal)} (전체 데이터 사용)</button>
    </div>
    <p class="muted" id="scopeHint"></p>
    <p class="rankNote" id="rankSource" hidden><a href="https://matbench-discovery.materialsproject.org/?sort=-F1" target="_blank" rel="noopener noreferrer" data-en="Official F1 leaderboard ↗">공식 F1 표 ↗</a> <span data-en="(215,488 unique prototypes, force models)">(고유 원형 215,488개, 힘 예측 모델)</span></p>
    <div class="mdOption">
     <label><input type="checkbox" id="timeMD" aria-controls="mdValues" aria-describedby="mdHelp"><span data-en="Measure MD speed">분자동역학(MD) 계산 속도 측정</span></label>
     <p id="mdHelp" data-en="Compare the time it takes to calculate one step of atomic motion in two cells. The Yb₂CrSbO₆ cell has 10 atoms. Repeating it 2 × 2 × 2 gives 80 atoms.">원자의 움직임을 한 스텝 계산하는 데 걸리는 시간을 재요. Yb₂CrSbO₆ 기본 셀(원자 10개)과 2×2×2로 반복한 셀(원자 80개)을 비교해요.</p>
     <div id="mdValues" hidden><div class="inputs"><label data-en="Steps per cell">셀별 MD 스텝<input type="number" id="nMD" value="60" min="1" max="1000000"></label><label data-en="Time step Δt">시간 간격 Δt<input type="number" max="10000" step="any" value="1" id="dtMD">fs</label></div><div class="muted" id="mdLabel"></div></div>
    </div>
    </div>
   </section>
   <section class="suiteCard">
    <label class="suiteToggle"><input id="enableMB" type="checkbox" autocomplete="off" aria-controls="pickTasks">
     <span><span id="matbenchTitle">Matbench</span><small id="benchMB"></small></span></label>
    <div class="suiteOptions" id="pickTasks" role="group" aria-labelledby="matbenchTitle" hidden>
     <div class="line"><h3 data-en="Matbench tasks">Matbench 과제 선택 <small id="nChosen"></small></h3><button id="allTasks" class="jump" data-en="Select all / clear">전체 선택 / 해제</button></div>
     <p class="muted"><span data-en="Each task uses the five official folds.">각 과제는 공식 폴드 5개로 평가해요.</span>${extra.demo?'':' <span data-en="Studio downloads data for each task the first time it runs.">처음 실행할 때 필요한 데이터를 내려받아요.</span>'}</p>
     <div id="taskSet">${config.tasks.map(k=>{
       return `<label><input type="checkbox" value="${esc(k)}"><span>${taskCaption(k)}</span></label>`;
     }).join('')}</div>
    </div>
   </section>
   </div></section>
   ${studio?'':`<details class="quickHelp"><summary data-en="Start on the server">서버에서 시작하기</summary>
    <p data-en="Install PyTorch with CUDA support before starting Studio.">CUDA를 지원하는 PyTorch를 설치한 뒤 Studio를 시작해 주세요.</p>
    <code class="setup">python -m pip install -e ".[all]"<br>python start.py</code>
   </details>`}</div>
   <aside><section class="card planPanel">
    <div class="planCover">
    <svg aria-hidden="true" viewBox="0 0 173 128" fill="none"><g stroke="#77cfbc" stroke-width=".9">
    <path d="M10 60 50 37 90 60 90 106 50 129 10 106Z M50 83 90 60M50 83 10 60M50 83v46M50 37V-9L90-32 130-9V37L90 60M50 37 90 14 130 37M90 14V-32 M90 60 130 37 170 60 170 106 130 129 90 106 M90 60 130 83 170 60M130 83v46"/></g><g fill="#a9edd8"><circle cx="50" cy="37" r="3"/><circle cx="90" cy="60" r="4"/><circle cx="90" cy="14" r="3"/><circle cx="130" cy="37" r="3"/><circle cx="130" cy="83" r="4"/><circle cx="90" cy="106" r="3"/><circle cx="50" cy="83" r="3"/></g></svg>
    <div>${studio?'<span data-en="Run summary">실행 요약</span>':'<span data-en="Settings preview">설정 미리보기</span>'}<span id="planDevice"></span></div><strong id="planModel"></strong></div>
   <div class="pad"><ol id="planList"></ol>
   ${studio?'':'<code class="setup" id="commandText"></code>'}
   <div id="formHint" role="status"></div><div id="launchError" role="alert" class="bad"></div><button id="launch" class="btn primary" aria-describedby="formHint" disabled></button></div></section>
   ${studio?`<section class="card pad recent" id="recentRuns" tabindex="-1"><div class="line"><h2 data-en="Previous runs">이전 실행</h2><button class="jump" id="reload" data-en="Refresh">새로고침</button></div><div id="myRuns"></div></section>
      <dialog id="removeDialog"><h2 data-en="${extra.demo?'Hide this example?':'Delete this run?'}">${extra.demo?'목록에서 이 예제를 숨길까요?':'이 실행 기록을 삭제할까요?'}</h2><p id="removeName"></p>
        ${extra.demo?'<p data-en="Reload the page to show this example again.">페이지를 새로고침하면 예제가 다시 보여요.</p>':'<p data-en="This permanently deletes the report and result files from the server. Checkpoints are kept.">서버에서 이 실행의 리포트와 결과 파일을 영구 삭제해요. 체크포인트는 그대로 남아요.</p>'}
        <div id="removeError" class="bad" role="alert"></div><div class="flex"><button class="btn" autofocus id="keepRun" data-en="Cancel">취소</button><button class="btn" id="removeRun" data-en="${extra.demo?'Hide':'Delete'}">${extra.demo?'숨기기':'삭제'}</button></div></dialog>`:''}
   </aside></div>`;
  bindLanguage($('studio'));
  renderModels('');
  $('model').onchange=()=>{
    $('launchError').textContent='';
    if(currentModel().id===activeFamily)fields();
    else suiteOptions();
  };
  $('enableWBM').onchange=$('enableMB').onchange=fields;
  $('nWBM').value=96;
  $('presets').onclick=e=>{
    if(!e.target.dataset.count)return;
    $('nWBM').value=e.target.dataset.count;
    $('launchError').textContent='';
    fields();
  };
  $('studio').oninput=ev=>{
    if(ev.target.id==='model')return;
    $('launchError').textContent='';
    if(ev.target.id!=='enableMB'&&ev.target.id!=='enableWBM')fields();
  };
  $('allTasks').onclick=()=>{
    const boxes=[...$('taskSet').querySelectorAll('input:not(:disabled)')];
    const on=!boxes.every(b=>b.checked);boxes.forEach(b=>b.checked=on);fields();
  };
  if(studio){
    $('stopRun').onclick=requestStop;
    historySetup();dropSetup();linkSetup();
  }
  $('launch').onclick=async()=>{
    if(!studio){
      try{await navigator.clipboard.writeText($('commandText').textContent);$('launch').textContent=tr('복사 완료','Copied')}
      catch(e){
        const range=document.createRange();range.selectNodeContents($('commandText'));
        const sel=window.getSelection();sel.removeAllRanges();sel.addRange(range);
        $('launch').textContent=tr('Ctrl+C 또는 ⌘C로 명령을 복사해 주세요','Press Ctrl+C or ⌘C to copy');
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
      renderModels();
      for(const input of $('taskSet').querySelectorAll('input')){
        input.nextElementSibling.innerHTML=taskCaption(input.value);
      }
      if(!studio)$('studioTab').textContent=tr('실행 설정','Run settings');
      describeBenchmarks(currentModel());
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
    updateStudio();
    if(view==='studio')updateStatus();
    else updateStopControl();
  }catch(e){showAlert('',e.issue||'connection')}
}
function configureOffline(){
  const tasks=Object.keys(labels).filter(k=>k!=='WBM').map(k=>'matbench_'+k);
  const files=names=>names.map(name=>({id:name,name}));
  const both=['matbench','discovery'],devices=['cuda'];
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
  const key=modelKey(model,file);
  renderModels(key);
  if($('model').value!==key)return false;
  $('model').onchange();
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
  for(const id of ['model','sourceURL','repoFile','dropZone','rescan'])$(id).disabled=locked;
  for(const b of $('recentLinks').querySelectorAll('button'))b.disabled=locked;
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
      status.textContent=tr('모델이나 파일의 전체 주소를 입력해 주세요.','Enter the full URL of the model or file.');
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
      remove.setAttribute('aria-label',tr(open.textContent+' 링크 기록 삭제','Remove link to '+open.textContent));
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
      status.textContent=tr('데모에는 링크만 저장해요. 파일을 받으려면 Studio에 같은 링크를 붙여 넣어 주세요.','The demo saves the link only. Paste it in Studio to download the file.');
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
            status.textContent=tr('파일을 하나 고른 뒤 ‘가져오기’를 눌러 주세요.','Choose a file and click Import.');return;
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
