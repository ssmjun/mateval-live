// Static reports generate commands only. Studio reads a server-side model registry.
'use strict';
let busyLaunch=false, readCount=0, observedFiles='', lastHistory='', lostWeight=false;
const selectedTasks=()=>Array.from($('taskSet').querySelectorAll('input:checked:not(:disabled)')).map(b=>b.value);
function currentModel(){return config?.models.find(m=>m.id===$('model')?.value)}
function updateStudio(){
  if(!config||!$('model'))return;
  if(!studio){fields();return}
  const runs=config.runs||[], history=JSON.stringify(runs);
  if(history!==lastHistory){
    $('myRuns').innerHTML=runs.map(r=>`<button data-run="${esc(r.id)}"><div class="line"><b>${esc(r.model)}</b>${pill(({running:'실행 중',complete:'완료',failed:'오류',interrupted:'중단'})[r.status]||r.status,r.status==='failed'?'warn':'neutral')}</div>${r.checkpoint?'<p>'+esc(r.checkpoint)+'</p>':''}<small>${esc(r.id)} ↗</small></button>`).join('')||'<p class="muted">평가를 시작하면 여기에 기록이 남습니다.</p>';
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
  if(fresh)lostWeight=false;
  if(old&&!files.some(f=>f.id===old))lostWeight=true;
  $('checkpoint').innerHTML='<option value="">'+(files.length?'파일 선택':'호환되는 파일 없음')+'</option>'+
       files.map(f=>`<option value="${esc(f.id)}">${esc(f.name)}</option>`).join('');
  if(!lostWeight&&old)$('checkpoint').value=old;
  else if(!lostWeight&&files.length===1)$('checkpoint').value=files[0].id;
  $('checkpoint').disabled=!files.length;
  $('fileCount').textContent=studio?'서버에서 '+files.length+'개 발견':'예제 파일 '+files.length+'개';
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
  if(m.requires_checkpoint&&!data.checkpoint)msg=lostWeight?'선택한 파일이 변경되었습니다. 다시 선택하세요.':'체크포인트 파일을 선택하세요.';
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
    f?[(f.size>=1048576?fixed(f.size/1048576,2)+' MiB':fixed(f.size/1024,1)+' KiB'),new Date(f.mtime*1000).toLocaleString('ko-KR')+' 수정','실행 시 원본을 복사해 고정합니다.'].join('  ·  '):
    '서버의 체크포인트 루트 아래 '+(dir||'등록된 하위 폴더')+'에 파일을 넣어 주세요. 5초마다 갱신됩니다.';
  $('pickTasks').hidden=!mb;$('pickCrystal').hidden=!wbm;$('mdValues').hidden=!md;
  $('mdLabel').innerHTML=md&&d.md_steps>0&&d.dt_fs>0?`셀별 측정 ${physical(d.md_steps*d.dt_fs)} · 예열 10스텝 제외`:'';
  $('nChosen').textContent=d.tasks.length+' / '+(m.tasks?.length??config.tasks.length)+'개 선택';
  const captions={
    chgnet_probe:'한 체크포인트를 공유합니다. Matbench는 고정된 CHGNet 특징으로 폴드마다 선형 예측기를 학습합니다. Discovery는 원자와 셀을 직접 최적화합니다.',
    composition:'원소별 특징을 고정하고 과제와 폴드마다 새 예측기를 학습합니다. 입력은 원소 비율입니다.',
    both:'물성 예측은 ExtraTrees, 구조 최적화와 MD는 CHGNet을 사용합니다. 장치 선택은 CHGNet에 적용됩니다.',
    baseline:'원소별 원자 비율로 다섯 폴드에서 ExtraTrees를 각각 학습합니다.',
    chgnet:'내장 CHGNet 0.3.0 가중치로 구조를 최적화합니다.'
  };
  $('modelCaption').textContent=captions[m.id]||'서버에 등록한 Python 모듈로 지원 과제를 평가합니다.';
  const plan=[];
  plan.push(['모델 준비',f?f.name:m.label]);
  if(wbm)plan.push(['WBM 산화물 일부',number(d.limit)+'개 × '+number(d.steps)+'회 · FIRE']);
  if(mb)plan.push(['Matbench v0.1',number(d.tasks.length)+'개 과제 · '+number(d.tasks.length*5)+'개 폴드']);
  if(md)plan.push(['별도 MD 속도 측정','10 / 80원자 · 셀별 '+number(d.md_steps)+'스텝']);
  plan.push(['검산 및 저장','HTML · CSV · JSON · JSONL']);
  $('planList').innerHTML=plan.map(([a,b],i)=>`<li><span>${i+1}</span><div><b>${esc(a)}</b><small>${esc(b)}</small></div></li>`).join('');
  $('formHint').textContent=msg;
  const running=!!config.runs?.some(r=>r.status==='running');
  $('launch').disabled=!!msg||busyLaunch||running;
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
  $('studio').innerHTML=`<div class="heading"><div><div class="kicker">${studio?'EXPERIMENT STUDIO':'OFFLINE REPORT'}</div><h1>${studio?'새 실험':'실행 설정 미리보기'}</h1></div><small>${studio?'모델과 가중치는 Python 서버에서 불러옵니다.':'오프라인 예시 · 실제 평가는 Studio에서 실행하세요.'}</small></div>
   <div class="launchGrid"><section class="card pad">
   <div class="line"><h2>모델 선택</h2>${studio?'<button class="jump" id="rescan">폴더 새로고침 ↻</button>':''}</div>
   <div class="selectGrid"><label>등록 모델<select id="model">${models.map(m=>`<option value="${esc(m.id)}">${esc(m.label)}</option>`).join('')}</select></label>
   <label>평가 범위<select id="suite"></select></label>
   <label>장치<select id="device"></select></label></div>
   <div id="weights"><div class="line"><label for="checkpoint"><b>체크포인트</b></label><span id="fileCount"></span></div>
    <select id="checkpoint"></select><small id="weightMeta"></small></div>
   <p class="muted" id="modelCaption"></p>
   <div id="pickTasks"><div class="line"><h2>Matbench <small id="nChosen"></small></h2><button id="allTasks" class="jump">전체 선택 / 해제</button></div>
   <div id="taskSet">${config.tasks.map(k=>`<label><input type="checkbox" value="${esc(k)}"><span>${esc(labels[k.replace(/^matbench_/,'')]||k)}<small>${esc(k.replace(/^matbench_/,''))}</small></span></label>`).join('')}</div>
   <p class="muted">과제별로 5개 공식 분할을 사용합니다. 첫 평가 시 데이터 다운로드가 필요합니다. 대형 구조 과제는 오래 걸릴 수 있습니다.</p></div>
   <div id="pickCrystal"><h2>Matbench Discovery <span class="pill warn">WBM 부분 평가</span></h2>
    <div class="inputs"><label>물질 수<input type="number" min="1" max="96" value="3" id="nWBM"></label>
    <label>구조당 평가 횟수<input type="number" value="80" min="1" max="10000" id="nSteps"></label></div>
    <p class="muted">최대 96개 산화물의 구조를 평가합니다. 에너지 기준이 검증된 모델에서 안정성도 채점합니다.</p>
    <label class="flex"><input type="checkbox" id="timeMD"> 별도로 MD 속도 측정 · 10원자 및 80원자</label>
    <div id="mdValues"><div class="inputs"><label>셀별 MD 스텝<input type="number" id="nMD" value="60" min="1"></label><label>Δt<input type="number" min="0.001" step="any" value="1" id="dtMD">fs</label></div><div class="muted" id="mdLabel"></div></div>
   </div></section>
   <aside><div class="card pad planPanel"><div class="line"><h2>실행 순서</h2>${pill(studio?'서버 실행':'설정 예시','neutral')}</div>
   <ol id="planList"></ol>
   ${studio?'':'<code class="setup" id="commandText"></code>'}
   <div id="formHint" role="status"></div><div id="launchError" role="alert" class="bad"></div><button id="launch" class="btn primary"></button></div>
   ${studio?'<div class="card pad"><div class="line"><h2>이전 실행</h2><button class="jump" id="reload">새로고침</button></div><div id="myRuns"></div></div>':
   '<div class="card pad"><h2>서버에서 시작하기</h2><p>프로젝트 폴더에서 아래 명령을 실행한 뒤, 열린 웹 화면에서 모델과 파일을 선택하세요.</p><code class="setup">python -m pip install -e ".[all]"</code><code class="setup">python scripts/prepare_checkpoints.py</code><code class="setup">python -m matfm_live studio --models models.json</code></div>'}
   <div class="card pad"><h2>내 코드 연결</h2><p>모델 구조별로 로더를 한 번 등록한 뒤 같은 형식의 가중치만 바꿔 선택합니다. 로더와 지원 과제는 models.json에서 설정합니다.</p><p class="muted">예제 가중치 생성</p><code class="setup">python scripts/prepare_checkpoints.py</code></div></aside></div>`;
  const first=models.find(m=>m.checkpoints?.length);
  if(first)$('model').value=first.id;
  else if(studio)$('model').value='baseline';
  $('model').onchange=suiteOptions;
  $('studio').oninput=ev=>{
    if(ev.target.id==='model')return;
    if(ev.target.id==='checkpoint')lostWeight=false;
    $('launchError').textContent='';fields();
  };
  $('allTasks').onclick=()=>{
    const boxes=[...$('taskSet').querySelectorAll('input:not(:disabled)')];
    const on=!boxes.every(b=>b.checked);boxes.forEach(b=>b.checked=on);fields();
  };
  if(studio)$('reload').onclick=$('rescan').onclick=()=>getConfig();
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
    {id:'chgnet_probe',module:'examples.chgnet_probe',label:'CHGNet · 체크포인트',suites:both,devices,requires_checkpoint:true,checkpoints:files(['chgnet-0.3.0.safetensors'])},
    {id:'composition',module:'examples.composition_weights',label:'조성 기반 예제 · 체크포인트',suites:['matbench'],requires_checkpoint:true,checkpoints:files(['periodic-pca-3.json','periodic-pca-6.json'])},
    {id:'both',label:'ExtraTrees + CHGNet',suites:both,devices},
    {id:'baseline',label:'ExtraTrees',suites:['matbench']},
    {id:'chgnet',label:'CHGNet 0.3.0',suites:['discovery'],devices}
  ]};
  $('studioTab').hidden=false;$('studioTab').textContent='실행 설정';drawStudio();
}
setInterval(()=>{if(studio&&view==='studio'&&!document.hidden&&!busyLaunch)getConfig()},5000);
