// Matbench v0.1. The input column describes the dataset, not a model's featurizer.
// https://github.com/materialsproject/matbench/blob/main/matbench/matbench_v0.1_dataset_metadata.json
// https://hackingmaterials.lbl.gov/matminer/dataset_summary.html
// https://github.com/materialsproject/public-docs/blob/main/methodology/dielectricity.md
'use strict';
const mbTargets={};
onLanguageChange(()=>Object.assign(mbTargets,{
  dielectric:{label:tr('굴절률','Refractive index'),source:'DFPT',input:tr('결정 구조','Crystal structure'),column:'n',unit:'unitless',origin:'Materials Project'},
  expt_gap:{label:tr('실험 밴드갭','Experimental band gap'),source:tr('실험','Experiment'),input:tr('조성','Composition'),column:'gap expt',unit:'eV',origin:tr('Zhuo 외','Zhuo et al.')},
  expt_is_metal:{label:tr('금속 여부(실험)','Metallicity (experiment)'),source:tr('실험','Experiment'),input:tr('조성','Composition'),column:'is_metal',unit:'',origin:tr('Zhuo 외','Zhuo et al.'),
    classes:[tr('비금속','Nonmetal'),tr('금속','Metal')],probability:tr('금속 확률','Probability of metallicity')},
  glass:{label:tr('합금의 완전 비정질 형성 여부','Fully amorphous alloy formation'),source:tr('실험','Experiment'),input:tr('조성','Composition'),column:'gfa',unit:'',origin:'Landolt–Börnstein',
    classes:[tr('완전 비정질 아님','Not fully amorphous'),tr('완전 비정질','Fully amorphous')],probability:tr('완전 비정질 형성 확률','Probability of fully amorphous formation')},
  jdft2d:{label:tr('2D 소재 박리 에너지','2D exfoliation energy'),source:'DFT',input:tr('결정 구조','Crystal structure'),column:'exfoliation_en',unit:'meV/atom',origin:'JARVIS'},
  log_gvrh:{label:tr('VRH 전단 탄성률의 상용로그','Log₁₀ VRH shear modulus'),source:'DFT',input:tr('결정 구조','Crystal structure'),column:'log10(G_VRH)',unit:'log10(GPa)',origin:'Materials Project'},
  log_kvrh:{label:tr('VRH 체적 탄성률의 상용로그','Log₁₀ VRH bulk modulus'),source:'DFT',input:tr('결정 구조','Crystal structure'),column:'log10(K_VRH)',unit:'log10(GPa)',origin:'Materials Project'},
  mp_e_form:{label:tr('원자당 형성 에너지','Formation energy per atom'),source:'DFT',input:tr('결정 구조','Crystal structure'),column:'e_form',unit:'eV/atom',origin:'Materials Project'},
  mp_gap:{label:tr('PBE 밴드갭','PBE band gap'),source:'DFT',input:tr('결정 구조','Crystal structure'),column:'gap pbe',unit:'eV',origin:'Materials Project'},
  mp_is_metal:{label:tr('금속 여부(DFT)','Metallicity (DFT)'),source:'DFT',input:tr('결정 구조','Crystal structure'),column:'is_metal',unit:'',origin:'Materials Project',
    classes:[tr('비금속','Nonmetal'),tr('금속','Metal')],probability:tr('금속 확률','Probability of metallicity')},
  perovskites:{label:tr('페로브스카이트 단위 셀당 형성 에너지','Perovskite formation energy per unit cell'),source:'DFT',input:tr('결정 구조','Crystal structure'),column:'e_form',unit:'eV/unit cell',origin:tr('Castelli 외','Castelli et al.')},
  phonons:{label:tr('포논 상태밀도의 최고 주파수 피크','Highest-frequency phonon DOS peak'),source:'DFPT',input:tr('결정 구조','Crystal structure'),column:'last phdos peak',unit:'cm^-1',origin:tr('Petretto 외','Petretto et al.')},
  steels:{label:tr('강철 항복 강도','Steel yield strength'),source:tr('실험','Experiment'),input:tr('조성','Composition'),column:'yield strength',unit:'MPa',origin:'Citrine'}
}));
function mbTarget(j){
  const key=typeof j==='string'?j:typeof j?.task==='string'?j.task:j?.task?.task||j?.meta?.task||j?.queued?.task;
  const name=typeof key==='string'?key.replace(/^matbench_/,''):'';
  return Object.hasOwn(mbTargets,name)?mbTargets[name]:undefined;
}
function mbClass(j,value){
  if(value!==0&&value!==1&&typeof value!=='boolean')return '—';
  return (mbTarget(j)?.classes||tr(['음성','양성'],['Negative','Positive']))[Number(value)];
}
function mbProbability(j){return mbTarget(j)?.probability||tr('양성 확률','Positive class probability')}
function mbReference(j){
  const t=mbTarget(j);
  if(!t)return tr('기준값','Reference');
  if(isEnglish())return t.classes?t.source+' class':t.source==='Experiment'?'Measured value':t.source+' value';
  if(t.classes)return t.source+' 분류';
  return t.source==='실험'?'실험값':t.source+' 계산값';
}
function mbUnit(j){
  const unit=mbTarget(j)?.unit??j?.task?.unit??'';
  return unit==='unitless'?tr('무차원','unitless'):unit==='cm^-1'?'cm⁻¹':unit==='log10(GPa)'?'log₁₀(GPa)':unit;
}
