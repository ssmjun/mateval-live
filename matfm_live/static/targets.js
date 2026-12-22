// Matbench v0.1. The input column describes the dataset, not a model's featurizer.
// https://github.com/materialsproject/matbench/blob/main/matbench/matbench_v0.1_dataset_metadata.json
// https://hackingmaterials.lbl.gov/matminer/dataset_summary.html
// https://github.com/materialsproject/public-docs/blob/main/methodology/dielectricity.md
'use strict';
const mbTargets={
  dielectric:{label:'굴절률',source:'DFPT',input:'결정 구조',column:'n',unit:'unitless',origin:'Materials Project'},
  expt_gap:{label:'실험 밴드갭',source:'실험',input:'조성',column:'gap expt',unit:'eV',origin:'Zhuo 외'},
  expt_is_metal:{label:'금속 여부(실험)',source:'실험',input:'조성',column:'is_metal',unit:'',origin:'Zhuo 외',
    classes:['비금속','금속'],probability:'금속 확률'},
  glass:{label:'합금의 완전 비정질 형성 여부',source:'실험',input:'조성',column:'gfa',unit:'',origin:'Landolt–Börnstein',
    classes:['완전 비정질 아님','완전 비정질'],probability:'완전 비정질 형성 확률'},
  jdft2d:{label:'2D 소재 박리 에너지',source:'DFT',input:'결정 구조',column:'exfoliation_en',unit:'meV/atom',origin:'JARVIS'},
  log_gvrh:{label:'VRH 전단 탄성률의 상용로그',source:'DFT',input:'결정 구조',column:'log10(G_VRH)',unit:'log10(GPa)',origin:'Materials Project'},
  log_kvrh:{label:'VRH 체적 탄성률의 상용로그',source:'DFT',input:'결정 구조',column:'log10(K_VRH)',unit:'log10(GPa)',origin:'Materials Project'},
  mp_e_form:{label:'원자당 형성 에너지',source:'DFT',input:'결정 구조',column:'e_form',unit:'eV/atom',origin:'Materials Project'},
  mp_gap:{label:'PBE 밴드갭',source:'DFT',input:'결정 구조',column:'gap pbe',unit:'eV',origin:'Materials Project'},
  mp_is_metal:{label:'금속 여부(DFT)',source:'DFT',input:'결정 구조',column:'is_metal',unit:'',origin:'Materials Project',
    classes:['비금속','금속'],probability:'금속 확률'},
  perovskites:{label:'페로브스카이트 단위 셀당 형성 에너지',source:'DFT',input:'결정 구조',column:'e_form',unit:'eV/unit cell',origin:'Castelli 외'},
  phonons:{label:'포논 상태밀도의 최고 주파수 피크',source:'DFPT',input:'결정 구조',column:'last phdos peak',unit:'cm^-1',origin:'Petretto 외'},
  steels:{label:'강철 항복 강도',source:'실험',input:'조성',column:'yield strength',unit:'MPa',origin:'Citrine'}
};
function mbTarget(j){
  const key=typeof j==='string'?j:typeof j?.task==='string'?j.task:j?.task?.task||j?.meta?.task||j?.queued?.task;
  const name=typeof key==='string'?key.replace(/^matbench_/,''):'';
  return Object.hasOwn(mbTargets,name)?mbTargets[name]:undefined;
}
function mbClass(j,value){
  if(value!==0&&value!==1&&typeof value!=='boolean')return '—';
  return (mbTarget(j)?.classes||['음성','양성'])[Number(value)];
}
function mbProbability(j){return mbTarget(j)?.probability||'양성 확률'}
function mbReference(j){
  const t=mbTarget(j);
  if(!t)return '기준값';
  if(t.classes)return t.source+' 분류';
  return t.source==='실험'?'실험값':t.source+' 계산값';
}
function mbUnit(j){
  const unit=mbTarget(j)?.unit??j?.task?.unit??'';
  return unit==='unitless'?'무차원':unit==='cm^-1'?'cm⁻¹':unit==='log10(GPa)'?'log₁₀(GPa)':unit;
}
