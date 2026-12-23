// Language is a display preference. Never pass it to the evaluator or translate user data.
'use strict';
const languageKey='mateval.language';
let language='ko';
try{if(globalThis.localStorage?.getItem(languageKey)==='en')language='en'}catch{}
const isEnglish=()=>language==='en';
const tr=(ko,en)=>isEnglish()?en:ko;
const languageListeners=[];
function onLanguageChange(update){
  languageListeners.push(update);
  update();
}
function setLanguage(next){
  if(!['ko','en'].includes(next)||next===language)return;
  language=next;
  try{globalThis.localStorage?.setItem(languageKey,next)}catch{}
  for(const update of languageListeners)update();
}

// Only bind explicitly marked labels, never replace form fields, their listeners or SVGs.
function bindLanguage(root){
  const updates=[];
  for(const el of root.querySelectorAll('[data-en],[data-en-label],[data-en-placeholder],[data-en-title]')){
    if(el.hasAttribute('data-en')){
      const text=Array.from(el.childNodes).find(n=>n.nodeType===3&&n.data.trim());
      if(text){
        const ko=text.data,en=ko.replace(ko.trim(),el.dataset.en);
        updates.push(()=>{text.data=tr(ko,en)});
      }
    }
    for(const [key,name] of [['enLabel','aria-label'],['enPlaceholder','placeholder'],['enTitle','title']]){
      if(el.dataset[key]!=null){
        const ko=el.getAttribute(name);
        updates.push(()=>el.setAttribute(name,tr(ko,el.dataset[key])));
      }
    }
  }
  onLanguageChange(()=>{for(const update of updates)update()});
}

// Archived reports and the server share the same keys. A pair supplies UI wording in both languages.
const serverCopy={
  "H₂, O₂, Si₂의 에너지 곡선을 PBE 기준과 비교했습니다.": ["H₂, O₂, Si₂의 에너지 곡선을 PBE 기준과 비교했어요.", "Energy curves for H₂, O₂ and Si₂ compared with PBE."],
  "MgO의 300 K 열전도도입니다. 예제는 작은 초격자와 성긴 격자망을 사용합니다.": ["작은 초격자와 성긴 격자망으로 300 K에서 MgO의 열전도도를 계산했어요.", "MgO thermal conductivity at 300 K using a small supercell and a coarse mesh."],
  "구리 100스텝을 계산했습니다. DynaMat 기준 궤적을 받지 못해 비교 점수는 없습니다.": ["구리의 움직임을 100스텝 계산했어요. DynaMat 기준 궤적을 받지 못해 비교 점수는 없어요.", "100 steps for copper. No score is available because the DynaMat reference trajectory was unavailable."],
  "모델 모듈의 Python 문법을 확인하세요.": "Check the Python syntax in the model module.",
  "등록한 평가와 호환되는 모델 함수가 없습니다.": ["이 평가에 맞는 모델 함수가 없어요. 모델의 지원 과제를 확인하세요.", "No compatible model function is registered for this evaluation."],
  "저장된 점수와 평가 기록을 검증할 수 없습니다.": ["저장된 점수와 평가 기록을 검증하지 못했어요.", "Could not verify the saved scores and run log."],
  "평가 데이터, 물질 목록 또는 평가 조건이 달라 비교할 수 없습니다.": ["평가 데이터나 물질 목록, 평가 조건이 달라요. 같은 조건으로 실행한 기록을 골라 주세요.", "The datasets, material lists or evaluation settings differ. These runs cannot be compared."],
  "같은 과제를 끝낸 실행 두 개를 선택하세요.": "Select two runs that completed the same task.",
  "비교할 최종 점수가 없습니다.": ["비교할 최종 점수가 없어요. 평가를 마친 기록을 골라 주세요.", "No final score is available for comparison."],
  "유효한 예측이 있는 물질 목록이 다릅니다.": ["유효한 예측이 있는 물질 목록이 달라요.", "The sets of materials with valid predictions differ."],
  "조건이 같은 이전 완료 기록이 없습니다.": ["같은 조건으로 평가를 마친 이전 기록이 없어요.", "No previous completed run has matching settings."],
  "등록된 모델을 선택하세요.": "Select a registered model.",
  "사용 가능한 모델을 선택하세요.": "Choose an available model.",
  "선택한 모델이 지원하지 않는 평가입니다.": ["이 모델은 선택한 평가를 지원하지 않아요. 다른 모델을 골라 주세요.", "This model does not support this benchmark."],
  "과제 목록을 확인하세요.": "Check the list of tasks.",
  "Matbench 과제를 하나 이상 선택하세요.": "Select at least one Matbench task.",
  "이 모델이 지원하는 과제를 선택하세요.": "Select a task this model supports.",
  "GPU 확인": "GPU check",
  "장치 설정이 변경됐어요. 화면을 새로고침하세요.": "The device setting has changed. Refresh the page.",
  "Discovery 과제 선택을 확인하세요.": "Check the Discovery task selection.",
  "WBM 평가에는 Discovery가 필요합니다.": ["WBM을 평가하려면 Matbench Discovery를 선택하세요.", "WBM requires Discovery."],
  "MD 단계 수는 Discovery에서만 0~1000000으로 지정하세요.": ["Matbench Discovery를 선택하고 MD 스텝 수를 0~1,000,000 사이로 입력하세요.", "MD is available only with Discovery. Specify 0 to 1,000,000 steps."],
  "시간 간격은 0 초과 10000 fs 이하입니다.": ["시간 간격은 0보다 크고 10,000 fs 이하여야 해요.", "The time step must be greater than 0 and at most 10,000 fs."],
  "다른 비교를 처리 중입니다. 잠시 후 다시 시도하세요.": ["다른 결과를 비교하고 있어요. 잠시 후 다시 시도하세요.", "Another comparison is in progress. Try again shortly."],
  "실행 ID를 확인하세요.": "Check the run ID.",
  "현재 진행 중인 평가만 중지할 수 있습니다.": ["지금 실행 중인 평가만 중지할 수 있어요.", "Only the currently running evaluation can be stopped."],
  "이미 종료된 평가입니다.": ["이미 끝난 평가예요.", "This run has already finished."],
  "실행 기록을 찾을 수 없습니다.": ["실행 기록을 찾을 수 없어요. 목록을 새로고침해 주세요.", "Run not found."],
  "실행 폴더를 확인하세요.": "Check the run folder.",
  "기록 파일이 없거나 변경되었습니다. 실행 폴더를 확인하세요.": ["실행 기록 파일이 없거나 바뀌었어요. 실행 폴더를 확인하세요.", "The log is missing or has changed. Check the run folder."],
  "실행 폴더가 변경되었습니다.": ["실행 폴더가 바뀌었어요. 목록을 새로고침해 주세요.", "The run folder has changed."],
  "실행 폴더에 별도 파일이나 링크가 있어 삭제하지 않았습니다.": ["실행 폴더에 다른 파일이나 링크가 있어 아무것도 삭제하지 않았어요.", "The folder contains additional files or links. Nothing was deleted."],
  "Hugging Face 모델 주소를 확인하세요.": "Check the Hugging Face model URL.",
  "다른 파일을 받고 있어요. 잠시 후 다시 시도하세요.": "Another download is in progress. Try again shortly.",
  "공개 가중치 링크를 확인하세요.": "Check the public link to the weights.",
  "이 모델은 링크로 가중치를 추가할 수 없습니다.": ["이 모델은 링크로 가중치를 추가할 수 없어요.", "This model does not support importing weights from a link."],
  "다른 파일을 받는 중입니다. 잠시 후 다시 시도하세요.": ["다른 파일을 받고 있어요. 잠시 후 다시 시도하세요.", "Another download is in progress. Try again shortly."],
  "파일 이름이 너무 깁니다.": ["파일 이름을 더 짧게 바꿔 주세요.", "The filename is too long."],
  "모델과 파일 이름을 확인하세요.": "Check the model and filename.",
  "uploads 폴더가 실행 모델에 연결되어 있어 파일을 보관할 수 없습니다.": ["uploads 폴더가 모델에 연결돼 있어 파일을 보관할 수 없어요.", "The uploads folder is linked to a model and cannot be used for storage."],
  "모델 패키지를 설치하거나 전용 Python 환경을 지정하세요.": "Install the model package or specify its Python environment.",
  "실행이 중단되었거나 일부 과제가 실패했습니다. 로컬 터미널의 기록을 확인하세요.": ["평가가 중단됐거나 일부 과제가 실패했어요. 서버 터미널에서 실행 기록을 확인하세요.", "The run stopped or some tasks failed. Check the local terminal."],
  "실행 중인 평가가 끝날 때까지 기다려 주세요.": "Wait for the current evaluation to finish.",
  "로컬 실행 파일을 읽거나 생성할 수 없습니다.": ["실행 파일을 읽거나 만들 수 없어요. 폴더 권한을 확인하세요.", "Could not read or create the local run files."],
  "예측값 또는 정답 누락": "Missing prediction or reference value",
  "분류 확률을 실수로 저장해야 합니다": ["분류 확률은 실수로 저장하세요", "Store class probabilities as floating-point numbers"],
  "분류 예측값은 확률이어야 합니다": ["분류 예측값은 확률로 입력하세요", "Classification predictions must be probabilities"],
  "분류 폴드에 양쪽 클래스가 필요합니다": ["각 폴드에 두 분류의 시료가 모두 있어야 해요", "Each classification fold must include both classes"],
  "표본 수 또는 단위 불일치": "Sample count or unit mismatch",
  "주 지표 불일치": "Primary metric mismatch",
  "데이터 또는 분할 버전 불일치": "Data or split version mismatch",
  "5개 폴드가 순서대로 있어야 합니다": ["폴드 5개를 순서대로 기록하세요", "Expected five folds in order"],
  "폴드별 학습 기록 불일치": "Training logs differ across folds",
  "학습 및 평가 건수 불일치": "Training or test count mismatch",
  "균형 정확도 불일치": "Balanced accuracy mismatch",
  "기록된 평균 또는 표준편차 불일치": "Mean or standard deviation differs from the log",
  "기록된 균형 정확도 불일치": "Balanced accuracy differs from the log",
  "WBM 개수 불일치": "WBM count mismatch",
  "WBM ID 불일치": "WBM ID mismatch",
  "좌표 기록 불일치": "Coordinate log mismatch",
  "결정 또는 평가 순서 불일치": "Crystal or evaluation order mismatch",
  "구조 좌표 누락": "Missing structure coordinates",
  "DFT 기준선 불일치": "DFT reference mismatch",
  "힘 수렴값 불일치": "Force convergence mismatch",
  "유효하지 않은 RMSD": "Invalid RMSD",
  "구조 점수 불일치": "Structure score mismatch",
  "에너지 기준선 불일치": "Energy reference mismatch",
  "에너지 오차 불일치": "Energy error mismatch",
  "에너지 기준을 확인할 수 없습니다": ["에너지 기준을 확인할 수 없어요", "Could not verify the energy reference"],
  "WBM 집계값 불일치": "WBM summary mismatch",
  "과제 또는 종료 기록 불일치": "Task or completion record mismatch",
  "정밀도": "Precision",
  "재현율": "Recall",
  "정확도": "Accuracy",
  "예측 누락": "Missing predictions",
  "건": "cases",
  "안정성, 전체 WBM": "Stability, full WBM",
  "안정성, 고유 구조 원형": "Stability, unique prototypes",
  "구조 최적화": "Structure relaxation",
  "대칭 일치 (10⁻⁵ Å)": "Symmetry match (10⁻⁵ Å)",
  "대칭 일치 (10⁻² Å)": "Symmetry match (10⁻² Å)",
  "구조 수 (10⁻⁵ Å)": "Structures (10⁻⁵ Å)",
  "개": "items",
  "포논 및 열전도도, κ 103": "Phonons and thermal conductivity, κ 103",
  "계산 실패 비율": "Failure rate",
  "허수 모드 비율": "Imaginary mode rate",
  "스펙트럼 W₁": "Spectral W₁",
  "분자동역학, MD": "Molecular dynamics (MD)",
  "에너지 RMSE": "Energy RMSE",
  "힘 RMSE": "Force RMSE",
  "RDF 오차": "RDF error",
  "ADF 오차": "ADF error",
  "vDOS 오차": "vDOS error",
  "압력 MAE": "Pressure MAE",
  "압력 오차": "Pressure error",
  "시스템 수": "Systems",
  "이원자 분자, PBE": "Diatomics, PBE",
  "에너지 MAE": "Energy MAE",
  "힘 MAE": "Force MAE",
  "결합 길이 오차": "Bond length error",
  "우물 깊이 오차": "Well depth error",
  "반발벽 거리 MAE": "Repulsive wall distance MAE",
  "진동 파수 오차": "Vibrational wavenumber error",
  "버전 미기재": "Version not specified",
  "기준 궤적의 셀 크기가 일정해야 합니다.": ["기준 궤적의 셀 크기가 일정해야 해요.", "The reference trajectory needs a constant cell size."],
  "1 fs 간격의 기준 궤적이 필요합니다.": ["1 fs 간격의 기준 궤적이 필요해요.", "The reference trajectory needs a 1 fs time step."],
  "온도 또는 압력 계산값이 유한하지 않습니다.": ["온도나 압력 계산값이 유한하지 않아요.", "Temperature or pressure is not finite."],
  "결합각을 계산할 수 없습니다.": ["결합각을 계산할 수 없어요.", "Could not compute bond angles."],
  "DynaMat 기준 궤적 확인": "Checking the DynaMat reference trajectory",
  "DynaMat 기준 궤적을 가져오지 못해 구리 예제의 모델 계산값만 표시합니다.": ["DynaMat 기준 궤적을 받지 못해 구리 예제의 모델 계산값만 보여 줘요.", "DynaMat reference unavailable. Only the model results for copper are shown."],
  "구리 NVT 100단계 예제입니다. CMDS는 8개 시스템을 모두 비교한 경우에만 표시합니다.": ["구리의 움직임을 NVT 조건에서 100스텝 계산했어요. CMDS는 8개 시스템을 모두 비교해야 볼 수 있어요.", "100 NVT steps for copper. CMDS requires a comparison across all eight systems."],
  "시스템별 NVT 20 ps를 계산합니다. CMDS에는 이 장비의 실행 시간이 반영됩니다.": ["각 시스템을 NVT 조건에서 20 ps 동안 시뮬레이션해요. CMDS에는 이 장비의 실행 시간이 반영돼요.", "20 ps of NVT per system. CMDS includes runtime on this machine."],
  "전체 궤적과 압력 비교가 필요합니다.": ["전체 궤적과 압력을 비교해야 해요.", "Full trajectory and pressure comparisons are required."],
  "비교 가능한 계산값이 없습니다. 모델 지원 범위와 실행 기록을 확인하세요.": ["비교할 수 있는 계산값이 없어요. 모델의 지원 범위와 실행 기록을 확인하세요.", "No comparable values. Check the supported tasks and the run log."],
  "실행이 중단되었습니다.": ["실행이 중단됐어요.", "Run interrupted."],
  "모델과 기준 데이터를 준비합니다.": ["모델과 기준 데이터를 준비하고 있어요.", "Preparing the model and reference data."],
  "추가 계산 환경을 설치하세요. pip install '.[discovery-all]'": "Install the extra dependencies with pip install '.[discovery-all]'",
  "기준 데이터를 불러오지 못했습니다. 다운로드와 캐시를 확인하세요.": ["기준 데이터를 불러오지 못했어요. 다운로드와 캐시를 확인하세요.", "Could not load reference data. Check the download and cache."],
  "과제를 계산하지 못했습니다. 로컬 실행 기록을 확인하세요.": ["과제를 실행하지 못했어요. 서버 터미널에서 실행 기록을 확인하세요.", "This task failed. Check the local run log."],
  "기준 파일의 크기가 제한을 초과했습니다.": ["기준 파일이 크기 제한을 넘었어요.", "The reference file exceeds the size limit."],
  "PhononDB 구조와 기준 열전도도 ID가 일치하지 않습니다.": ["PhononDB 구조와 기준 열전도도의 ID가 달라요.", "PhononDB structure IDs do not match the conductivity reference."],
  "열전도도 값의 형태나 범위를 확인하세요.": "Check the shape and range of the thermal conductivity values.",
  "원자에 작용하는 힘이 유한하지 않습니다.": ["원자에 작용하는 힘이 유한하지 않아요.", "Forces on atoms must be finite."],
  "허수 진동수 또는 유효하지 않은 진동수가 나타났습니다.": ["허수 진동수나 유효하지 않은 진동수가 나왔어요.", "Imaginary or invalid frequencies detected."],
  "300 K 격자 열전도도 기준값 준비": "Preparing the 300 K lattice thermal conductivity reference",
  "열전도도 값을 비교할 수 없습니다.": ["열전도도 값을 비교할 수 없어요.", "The thermal conductivity values cannot be compared."],
  "MgO 예시 구조와 축소한 격자로 계산한 300 K 열전도도입니다.": ["축소한 격자로 300 K에서 MgO 예제의 열전도도를 계산했어요.", "Thermal conductivity at 300 K for the MgO example on a reduced grid."],
  "PhononDB 기준 구조에서 계산한 300 K 열전도도입니다. 비교할 수 있는 시료만 평균에 포함합니다.": ["300 K에서 PhononDB 기준 구조의 열전도도를 계산했어요. 비교 가능한 시료만 평균에 포함해요.", "Thermal conductivity at 300 K for PhononDB structures. The mean includes only comparable samples."],
  "계산한 에너지에 유한하지 않은 값이 있습니다.": ["계산한 에너지 중 유한하지 않은 값이 있어요.", "Some computed energies are not finite."],
  "원자 간 거리에 따른 에너지 곡선을 PBE 기준과 비교합니다. 계산 가능한 분자의 평균입니다.": ["원자 간 거리에 따른 에너지 곡선을 PBE 기준과 비교해요. 계산을 마친 분자만 평균에 포함해요.", "Mean error against PBE energy curves across interatomic distances, averaged over successfully evaluated molecules."],
  "WBM 평가 범위를 확인하세요.": "Check the WBM scope.",
  "물질 수와 최적화 횟수는 정수로 입력하세요.": "Enter whole numbers for materials and relaxation steps.",
  "산화물 예제는 1~96개와 구조당 1~10,000회 평가를 지원합니다.": ["산화물은 1~96개, 구조당 평가 횟수는 1~10,000회로 설정하세요.", "Select 1–96 oxides and 1–10,000 evaluations per structure."],
  "WBM 표본은 1~256,962개, 전체는 256,963개입니다. 최대 500스텝입니다.": ["WBM 물질 수는 1~256,963개예요. 전체 평가에는 256,963개를 입력하세요. 구조당 최대 500스텝까지 계산해요.", "Select 1–256,962 WBM samples or all 256,963 materials. The limit is 500 steps."],
  "WBM ID 또는 정답 불일치": "WBM ID or reference mismatch",
  "최적화": "Relaxation",
  "최종 구조 변환": "Final structure conversion",
  "MP2020 보정 거부": "MP2020 correction rejected",
  "체크포인트 확인": "Checkpoint check",
  "모델 모듈과 지원 과제 확인": "Model module and supported task check",
  "선택한 모델에 해당 과제용 예측기가 없습니다.": ["이 모델에는 선택한 과제의 예측기가 없어요.", "This model has no predictor for this task."],
  "강철과 산화물 3개": "Steel and three oxides",
  "WBM 산화물 96개": "96 WBM oxides",
  "WBM 표본 3개": "WBM sample (3 materials)",
  "Matbench 시각화": "Matbench charts",
  "Discovery 전체 과제": "All Discovery tasks",
  "새로고침하면 예제가 복원됩니다.": ["새로고침하면 예제가 다시 보여요.", "Reload to restore the example."]
};
function serverMessage(text){
  if(typeof text!=='string')return text;
  if(Object.hasOwn(serverCopy,text)){
    const copy=serverCopy[text];
    return Array.isArray(copy)?tr(...copy):tr(text,copy);
  }
  if(!isEnglish())return text;
  if(text.startsWith('기록 검증 실패, '))return 'Log verification failed. '+serverMessage(text.slice('기록 검증 실패, '.length));
  return text.replace(/^폴드 (\d+)의 공식 ID 및 정답과 불일치$/,'Fold $1 does not match the official IDs and targets')
    .replace(/^폴드 (\d+) 점수 불일치$/,'Score mismatch in fold $1')
    .replace(/^(.*) 거리, 각도, 진동 분포 비교$/,'Comparing distance, angle and vibration distributions for $1')
    .replace(/^(.+) (변위|열전도도|에너지 곡선) (\d+\/\d+)$/,(_,id,k,n)=>
      id+', '+({'변위':'displacement','열전도도':'thermal conductivity','에너지 곡선':'energy curve'})[k]+' '+n)
    .replace(/^(.+?) 실패, (.+?), 서버 터미널을 확인하세요\.$/,(_,task,error)=>
      (task==='과제 실행'?'Evaluation':serverMessage(task))+' failed ('+error+'). Check the server terminal.');
}
