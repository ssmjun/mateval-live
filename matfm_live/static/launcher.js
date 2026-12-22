// Static reports generate commands only. Studio reads a server-side model registry.
'use strict';
let importing=false, busyLaunch=false, readCount=0, observedFiles='', lastHistory='', lostWeight=false;
const selectedTasks=()=>Array.from($('taskSet').querySelectorAll('input:checked:not(:disabled)')).map(b=>b.value);
function currentModel(){return config?.models.find(m=>m.id===$('model')?.value)}
function updateStudio(){
  if(!config||!$('model'))return;
  if(!studio){fields();return}
  const runs=config.runs||[], history=JSON.stringify(runs);
  if(history!==lastHistory){
    $('myRuns').innerHTML=runs.map(r=>`<button data-run="${esc(r.id)}"><div class="line"><b>${esc(config.models.find(m=>m.id===r.model)?.label||r.model)}</b>${pill(({running:'실행 중',complete:'완료',failed:'오류',interrupted:'중단'})[r.status]||r.status,r.status==='failed'?'warn':'neutral')}</div>${r.checkpoint?'<p>'+esc(r.checkpoint)+'</p>':''}<small>${esc(r.id)} ↗</small></button>`).join('')||'<p class="muted">평가를 시작하면 여기에 기록이 남습니다.</p>';
    lastHistory=history;
  }
  scanOptions(false);fields();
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
  $('fileCount').textContent=(studio?'서버 ':'예제 ')+files.length+'개';
}
function suiteOptions(){
  const m=currentModel(), opts=m.suites.length>1?['auto',...m.suites]:m.suites;
  $('suite').innerHTML=opts.map(s=>`<option value="${esc(s)}">${esc(({auto:'두 벤치마크',matbench:'Matbench',discovery:'Matbench Discovery'})[s])}</option>`).join('');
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
  const m=currentModel(),suite=$('suite').value;
  const mb=suite!=='discovery',wbm=suite!=='matbench';
  const md=wbm&&$('timeMD').checked;
  const data={model:m.id,suite,tasks:mb?selectedTasks():[],device:$('device').value,
    limit:wbm?+$('nWBM').value:1,steps:wbm?+$('nSteps').value:1,md_steps:md?+$('nMD').value:0,dt_fs:md?+$('dtMD').value:1};
  if(m.requires_checkpoint)data.checkpoint=$('checkpoint').value;
  const valid=(n,max)=>Number.isInteger(n)&&n>=1&&n<=max;
  let msg='';
  if(studio&&m.preset&&!m.installed)msg='서버에 '+(m.preset==='mace'?'MACE':'MatterSim')+' 환경을 연결하세요.';
  else if(m.requires_checkpoint&&!data.checkpoint)msg=lostWeight?'선택한 파일이 변경되었습니다. 다시 선택하세요.':'체크포인트 파일을 선택하세요.';
  else if(mb&&!data.tasks.length)msg='Matbench 과제를 한 개 이상 선택하세요.';
  else if(!valid(data.limit,96)||!valid(data.steps,10000))msg='물질 수는 1~96개, 평가 횟수는 1~10,000회입니다.';
  else if(md&&(!valid(data.md_steps,1000000)||!(data.dt_fs>0&&data.dt_fs<=10000)))msg='MD 스텝 수와 시간 간격을 확인하세요.';
  return {data,msg,mb,wbm,md};
}
function fields(){
  const m=currentModel();if(!m)return;
  const {data:d,msg,mb,wbm,md}=getPlan();
  const files=m.checkpoints||[], f=files.find(x=>x.id===d.checkpoint);
  const dir=m.id==='chgnet_probe'?'chgnet/':m.id==='composition'?'composition/':'';
  $('weightMeta').textContent=!studio?'설치 후 예제 생성 명령으로 준비할 수 있습니다.':
    f?[(f.size>=1048576?fixed(f.size/1048576,2)+' MiB':fixed(f.size/1024,1)+' KiB'),new Date(f.mtime*1000).toLocaleString('ko-KR')+' 수정','서버 파일'].join('  ·  '):
    '서버의 체크포인트 루트 아래 '+(dir||'등록된 하위 폴더')+'에 파일을 넣어 주세요. 5초마다 갱신됩니다.';
  $('pickTasks').hidden=!mb;$('pickCrystal').hidden=!wbm;$('mdValues').hidden=!md;
  $('mdLabel').innerHTML=md&&d.md_steps>0&&d.dt_fs>0?`셀별 측정 ${physical(d.md_steps*d.dt_fs)} · 예열 10스텝 제외`:'';
  $('nChosen').textContent=number(d.tasks.length)+' / '+(m.tasks?.length??config.tasks.length)+'개';
  const picked=d.tasks.map(k=>labels[k.replace(/^matbench_/,'')]||k);
  $('selectedNames').textContent=picked.length?(picked.slice(0,2).join(' · ')+(picked.length>2?' 외 '+(picked.length-2)+'개':'')):'평가할 과제를 선택하세요';
  $('addSDK').hidden=!(m.preset&&(!studio||!m.installed));
  $('sdkCmd').textContent=m.preset?'python -m pip install -e ".[all,'+m.preset+']"':'';
  $('scopeHint').textContent=(!m.preset&&m.id!=='chgnet_probe')?'에너지 기준이 검증된 모델은 안정성도 평가합니다.':
    m.preset||f?.name==='chgnet-r2scan.safetensors'?'구조와 수렴률을 측정합니다. 안정성은 평가에서 제외됩니다.':'CHGNet 기본 0.3.0에서 안정성도 채점합니다.';
  const captions={
    chgnet_probe:'Matbench는 고정한 특징으로 폴드별 예측기를 학습합니다. WBM은 에너지와 힘을 직접 계산합니다.',
    composition:'원소별 특징을 고정하고 과제와 폴드마다 새 예측기를 학습합니다. 입력은 원소 비율입니다.',
    both:'물성 예측은 ExtraTrees, 구조 최적화와 MD는 CHGNet을 사용합니다. 장치 선택은 CHGNet에 적용됩니다.',
    baseline:'원소별 원자 비율로 다섯 폴드에서 ExtraTrees를 각각 학습합니다.',
    chgnet:'내장 CHGNet 0.3.0 가중치로 구조를 최적화합니다.'
  };
  $('modelCaption').textContent=m.preset?'공개 가중치 · MIT   /   첫 실행 시 서버에 다운로드합니다.':captions[m.id]||'서버에 등록한 Python 모듈로 지원 과제를 평가합니다.';
  const plan=[];
  $('planModel').textContent=(f?.name||m.label).replace(/\.safetensors$|\.json$/,'');
  $('planDevice').textContent=d.device.toUpperCase();
  if(wbm)plan.push(['WBM 산화물 일부',number(d.limit)+'개 × '+number(d.steps)+'회 · FIRE']);
  if(mb)plan.push(['Matbench v0.1',number(d.tasks.length)+'개 과제 · '+number(d.tasks.length*5)+'개 폴드']);
  if(md)plan.push(['별도 MD 속도 측정','10 / 80원자 · 셀별 '+number(d.md_steps)+'스텝']);
  plan.push(['검산 및 저장','리포트 · 점수 · 실행 기록']);
  $('planList').innerHTML=plan.map(([a,b],i)=>`<li><span>${i+1}</span><div><b>${esc(a)}</b><small>${esc(b)}</small></div></li>`).join('');
  $('formHint').textContent=msg;
  const running=!!config.runs?.some(r=>r.status==='running');
  $('launch').disabled=!!msg||busyLaunch||importing||running;
  $('launch').textContent=studio?(running?'기존 작업 진행 중':busyLaunch?'시작하는 중…':'평가 시작  →'):'실행 명령 복사';
  if(!studio){
    const args=['python -m matfm_live run --model',m.module||m.id,'--suite',d.suite];
    if(f)args.push('--checkpoint','checkpoints/'+dir+f.name);
    if(mb)args.push('--task',d.tasks.length===13?'all':d.tasks.join(','));
    if(wbm)args.push('--limit',d.limit,'--steps',d.steps);
    if(m.requires_checkpoint||wbm)args.push('--device',d.device);
    if(md)args.push('--md-steps',d.md_steps,'--dt-fs',d.dt_fs);
    $('commandText').textContent=msg?'—':args.join(' ');
  }
}
function drawStudio(){
  const models=[...config.models].sort((a,b)=>Number(!!b.requires_checkpoint)-Number(!!a.requires_checkpoint));
  const section=(name,set)=>set.length?`<optgroup label="${name}">${set.map(m=>`<option value="${esc(m.id)}">${esc(m.label)}${m.preset&&studio&&!m.installed?'   (설치 필요)':''}</option>`).join('')}</optgroup>`:'';
  const options=section('내 체크포인트',models.filter(m=>m.requires_checkpoint))+
      section('공개 모델',models.filter(m=>m.preset))+
      section('기본 모델 및 등록 모듈',models.filter(m=>!m.requires_checkpoint&&!m.preset));
  $('studio').innerHTML=`<div class="heading studioHead"><div><h1>${studio?'새 실험':'실행 설정'}</h1>
     <p class="muted">${studio?'서버에서 사용할 모델과 평가 범위를 선택하세요.':'저장된 리포트입니다. 아래에서 서버용 명령을 만들 수 있습니다.'}</p></div></div>
   <div class="launchGrid"><div>
   <section class="card pad setupCard">
   <div class="line"><h2>모델</h2>${studio?'<button class="jump" id="rescan">목록 새로고침 ↻</button>':''}</div>
   <div class="selectGrid"><label>모델 선택<select id="model">${options}</select></label>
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
   <div id="addSDK" hidden><code id="sdkCmd" class="setup"></code><small>MACE와 MatterSim을 함께 쓸 때는 각각 별도 가상환경에 설치하세요. 준비 후 Studio를 다시 시작하세요.</small></div>
   </section>
   <section class="card pad setupCard">
   <div class="line"><h2>평가 범위</h2><select id="suite" aria-label="벤치마크 선택"></select></div>
   <details id="pickTasks"><summary><span>Matbench <small id="nChosen"></small></span><span id="selectedNames"></span></summary>
   <div class="line taskTools"><span class="muted">과제마다 공식 5개 폴드를 사용합니다.</span><button id="allTasks" class="jump">전체 선택 / 해제</button></div>
   <div id="taskSet">${config.tasks.map(k=>`<label><input type="checkbox" value="${esc(k)}"><span>${esc(labels[k.replace(/^matbench_/,'')]||k)}<small>${esc(k.replace(/^matbench_/,''))}</small></span></label>`).join('')}</div>
   <p class="muted">처음 실행할 때 데이터를 내려받습니다. 구조가 많은 과제는 오래 걸릴 수 있습니다.</p></details>
   <div id="pickCrystal"><h3>Matbench Discovery <small>WBM 산화물 일부</small></h3>
    <div class="inputs"><label>물질 수 <input type="number" min="1" max="96" value="3" id="nWBM"></label>
    <label>구조당 평가 횟수 <input type="number" value="80" min="1" max="10000" id="nSteps"></label></div>
    <p class="muted" id="scopeHint"></p>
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
   ${studio?'<section class="card pad recent"><div class="line"><h2>이전 실행</h2><button class="jump" id="reload">새로고침</button></div><div id="myRuns"></div></section>':''}
   </aside></div>`;
  const first=models.find(m=>m.checkpoints?.length);
  if(first)$('model').value=first.id;
  else if(studio)$('model').value='baseline';
  $('model').onchange=()=>{suiteOptions();if($('suite').value==='matbench')$('pickTasks').open=true;$('launchError').textContent=''};
  $('suite').onchange=()=>{if($('suite').value==='matbench')$('pickTasks').open=true;fields()};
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
    $('reload').onclick=$('rescan').onclick=()=>getConfig();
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
  suiteOptions();if($('suite').value==='matbench')$('pickTasks').open=true;updateStudio();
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
