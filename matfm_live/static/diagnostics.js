// Local, deterministic help. Nothing from a pasted URL, traceback or log becomes a link or command.
'use strict';
const issueHelp={
  uma:['UMA는 링크만으로 추가할 수 없어요',
    'UMA는 접근 승인이 필요해요. 승인 후에도 CHGNet 입력란에서는 실행할 수 없어요.',
    ['Meta UMA 페이지에서 사용 조건을 확인하고 접근 권한을 신청하세요.',
     '승인된 계정으로 계산 서버에서 hf auth login을 실행하고 hf auth whoami로 계정을 확인하세요.',
     'FAIRChem 계산기를 make_calculator()로 연결하고 models.json에 등록하세요.']],
  credentials:['인증 정보가 포함된 링크는 받지 않아요',
    '입력한 주소를 지웠어요. 토큰 없이 다운로드할 수 있는 공개 파일 주소를 사용하세요.'],
  page:['모델이나 파일 주소를 확인해 주세요',
    'Hugging Face에서는 모델이나 파일 주소를, GitHub에서는 Raw 또는 릴리스 파일 주소를 복사하세요.'],
  url:['공개 파일 주소를 확인해 주세요',
    'Hugging Face 또는 GitHub에서 로그인 없이 열리는 HTTPS 다운로드 링크를 사용하세요.'],
  file_type:['선택한 모델과 파일 형식이 달라요',
    'CHGNet은 .safetensors, 원소 임베딩은 .json만 지원해요. 다른 모델은 전용 모듈을 등록하세요.'],
  duplicate:['같은 이름의 파일이 있어요','기존 파일은 그대로 두었어요. 새 파일을 추가하려면 이름을 바꿔 주세요.'],
  private_file:['파일을 내려받을 권한이 없어요',
    '링크 가져오기는 로그인 없이 받을 수 있는 공개 파일만 지원해요. 권한이 있는 비공개 모델은 계산 서버에서 직접 연결하세요.'],
  not_found:['파일을 찾을 수 없어요','저장소의 파일명과 버전을 확인한 뒤 다운로드 링크를 다시 복사하세요.'],
  hf_gated:['모델 접근 승인이 필요해요',
    'Hugging Face 모델 페이지에서 사용 조건과 승인 상태를 확인하세요. 승인 후 계산 서버에서 hf auth whoami로 계정을 확인하세요.'],
  hf_auth:['계산 서버에서 Hugging Face 로그인이 필요해요',
    '서버 터미널에서 hf auth login 후 hf auth whoami로 계정을 확인하세요. 대시보드에는 토큰을 입력하지 마세요.'],
  hf_forbidden:['Hugging Face에서 접근을 거부했어요',
    '계산 서버의 hf auth whoami로 계정을 확인하고, 모델 접근 승인과 토큰의 읽기 권한을 확인하세요.'],
  disk_full:['서버 저장 공간이 부족해요',
    '서버에서 df -h . "$HOME" /tmp로 여유 공간과 계정 할당량을 확인하세요. 공간이 충분한 출력 폴더와 임시 폴더를 사용하세요.'],
  gpu_memory:['GPU 메모리가 부족해요',
    '서버에서 nvidia-smi로 여유 메모리를 확인하세요. 여유 있는 GPU나 더 작은 모델을 선택하고, 지원하면 CPU로 다시 시도하세요.'],
  gpu_unavailable:['계산 환경에서 GPU를 사용할 수 없어요',
    '서버에서 nvidia-smi와 PyTorch의 CUDA 지원 여부를 확인하세요. CPU를 지원하는 모델은 장치에서 CPU를 선택할 수 있어요.'],
  memory:['서버 메모리가 부족해요','동시에 실행 중인 작업을 확인하고 작은 표본으로 먼저 실행해 보세요.'],
  permission:['서버에서 파일에 접근할 수 없어요','계산 계정에 입력 파일 읽기 권한과 출력 폴더 쓰기 권한이 있는지 확인하세요.'],
  missing_dependency:['모델 실행에 필요한 패키지를 불러오지 못했어요',
    '서버 터미널에서 패키지 이름과 버전을 확인하고 Studio 또는 모델을 실행하는 Python 환경에 설치하세요.'],
  checkpoint_missing:['체크포인트 파일을 찾을 수 없어요','서버의 체크포인트 폴더를 확인하고 모델 옆 새로고침을 눌러 파일을 다시 선택하세요.'],
  checkpoint_invalid:['체크포인트를 불러오지 못했어요','모델 종류와 버전이 파일과 일치하는지 확인하세요. 다운로드가 중단됐다면 원본 파일을 다시 받으세요.'],
  network:['서버에서 파일을 받지 못했어요','계산 서버의 인터넷 연결과 원본 파일 주소를 확인한 뒤 다시 시도하세요.'],
  connection:['Studio 서버에 연결할 수 없어요','서버의 Studio 실행 상태와 접속 주소를 확인하세요. SSH로 접속 중이라면 포트 연결도 확인하세요.'],
  interrupted:['실행이 중단됐어요','서버 터미널의 마지막 기록과 남은 공간을 확인하세요. 중단한 실행은 자동으로 이어지지 않아요.'],
  unknown:['계산을 마치지 못했어요','계산 서버 터미널의 마지막 오류를 확인하세요. 같은 모델로 작은 표본을 실행하면 문제가 생긴 단계를 좁힐 수 있어요.']
};
const umaFile=name=>/^uma(?:[-_](?:s|m|l|xl|small|medium|large)(?:[-_][\w.+-]+)?)?(?: \(\d+\))?\.(?:pt|pth|ckpt|safetensors|bin)$/i.test(name);

// Browser hints supplement the server's stricter validation. Never fetch a pasted link to classify it.
function parseCheckpointLink(input){
  const value=typeof input==='string'?input.trim():'';
  if(/(?:hf_|github_pat_|ghp_)[a-z0-9_]{6,}|^bearer\s|@|#|\?(?!download=(?:1|true)$)/i.test(value))return {issue:'credentials'};
  if(/^(?:facebook\/)?uma(?:[\/_-]|$)/i.test(value)||umaFile(value))return {issue:'uma'};
  if(value.length>2048||!/^https:\/\/[a-z0-9.]+\/[a-z0-9._\/-]+(?:\?download=(?:1|true))?$/i.test(value)||value.includes('..'))return {issue:'url'};
  let url;
  try{url=new URL(value)}catch{return {issue:'url'}}
  const host=url.hostname,path=url.pathname;
  if((['huggingface.co','hf.co'].includes(host)&&/^\/facebook\/uma(?:[-_/]|$)/i.test(path))||
     umaFile(path.split('/').pop()))return {issue:'uma'};
  const parts=path.slice(1).split('/');
  if(parts.at(-1)==='')parts.pop();
  if(!parts.every(p=>/^[a-z0-9_][a-z0-9_.-]{0,159}$/i.test(p)))return {issue:'url'};
  if(host==='huggingface.co'){
    if(parts.length===2||parts.length===4&&parts[2]==='tree'&&parts[3]==='main'){
      return {repo:true,url:url.origin+'/'+parts.slice(0,2).join('/')};
    }
    if(parts.length<5||!['resolve','blob'].includes(parts[2]))return {issue:'page'};
    parts[2]='resolve';
  }else if(host==='github.com'){
    if(parts.length!==6||parts[2]!=='releases'||parts[3]!=='download')return {issue:'page'};
  }else if(host!=='raw.githubusercontent.com'||parts.length<4)return {issue:'url'};
  const file=parts.at(-1);
  const family=file.endsWith('.json')?'composition':file.endsWith('.safetensors')?'chgnet_probe':'';
  const address=url.origin+'/'+parts.join('/');
  if(address.length>2048||path.endsWith('/'))return {issue:'url'};
  return family?{family,url:address}:{issue:'file_type'};
}

function diagnosticCode(message,code){
  if(Object.hasOwn(issueHelp,code))return code;
  const fallback=[
    [/^같은 이름의 파일/,'duplicate'],[/^UMA는/,'uma'],[/^(파일 미리보기|Hugging Face 모델 페이지|GitHub 저장소 페이지|HTML 페이지)/,'page'],
    [/^인증 정보가 포함/,'credentials'],[/^Hugging Face 모델 주소/,'page'],[/^모델 파일 목록을/,'network'],
    [/^지원하는 파일이 없/,'file_type'],[/^(파일 접근이 거부|공개 접근이 제한)/,'private_file'],[/^(파일|모델)을 찾을 수 없습니다 \(404/,'not_found'],
    [/^지원하지 않는 확장자/,'file_type'],[/^선택한 모델과 파일 형식/,'checkpoint_invalid'],
    [/^저장 공간이 부족/,'disk_full'],[/^저장 폴더에 쓸/,'permission'],
    [/^등록 시간이|^다운로드가 비어/,'network'],[/^서버에 모델 검증용|\b(?:ModuleNotFoundError|ImportError)\b/,'missing_dependency'],
    [/\bGatedRepoError\b/,'hf_gated'],[/\bLocalTokenNotFoundError\b/,'hf_auth'],
    [/\bOutOfMemoryError\b/,'gpu_memory'],[/\bMemoryError\b/,'memory'],
    [/\bPermissionError\b/,'permission'],[/^Interrupted$/,'interrupted'],[/Failed to fetch|NetworkError/,'connection']
  ];
  return fallback.find(([pattern])=>pattern.test(message))?.[1];
}

function diagnosticCard(code,context='',technical=''){
  if(!Object.hasOwn(issueHelp,code))code='unknown';
  const [title,description,steps]=issueHelp[code];
  const commands=text=>esc(text).replace(/hf auth (?:login|whoami)|nvidia-smi|df -h \. &quot;\$HOME&quot; \/tmp|make_calculator\(\)|models\.json/g,'<code>$&</code>');
  const learn=code==='uma'?`<div class="helpLinks">
    <a href="https://huggingface.co/facebook/UMA" target="_blank" rel="noopener noreferrer">UMA 접근 신청 ↗</a>
    <a href="https://github.com/ssmjun/matfm-live/blob/main/docs/checkpoints.md#uma" target="_blank" rel="noopener noreferrer">서버 연결 방법 ↗</a></div>`:'';
  // Display only the exception kind, not arbitrary input, traces, paths or URLs.
  const kind=String(technical).match(/\b[A-Za-z][A-Za-z0-9_]{0,60}(?:Error|Exception)\b/)?.[0];
  return `<section class="helpCard" aria-label="문제 해결">
    ${context?'<div class="helpContext">'+esc(context)+'</div>':''}
    <strong>${esc(title)}</strong><div>${commands(description)}</div>
    ${steps?'<ol>'+steps.map(s=>'<li>'+commands(s)+'</li>').join('')+'</ol>':''}
    ${learn}${kind?'<details><summary>오류 정보</summary><code>'+esc(kind)+'</code>  자세한 기록은 서버 터미널에서 확인하세요.</details>':''}
  </section>`;
}
function showIssue(node,error,context=''){
  const code=diagnosticCode(error.message,error.issue);
  if(code)node.innerHTML=diagnosticCard(code,context);
  else node.textContent=(context?context+' — ':'')+error.message;
}
function runIssues(list,md){
  const groups=new Map();
  function add(label,message,code){
    const issue=diagnosticCode(message,code)||'unknown';
    if(!groups.has(issue))groups.set(issue,{message,labels:[]});
    groups.get(issue).labels.push(label);
  }
  for(const j of list){
    const r=reportOf(j);
    if(r.status==='failed')add(taskName(j),j.error||r.reason,j.issue);
  }
  if(md?.md_error)add('MD 속도 측정',md.md_error,md.md_issue);
  return Array.from(groups,([code,{labels,message}])=>diagnosticCard(code,labels.join(', '),message)).join('');
}
