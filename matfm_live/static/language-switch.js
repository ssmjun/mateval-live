// Run after the dashboard has registered its views. A language change redraws
// the current view. It must never call start(), openRun() or the run API.
'use strict';
const languageButton=$('languageSwitch');
onLanguageChange(()=>{
  if(document.documentElement)document.documentElement.lang=language;
  document.title=extra.demo?tr('MatEval Live 오프라인 미리보기','MatEval Live offline demo'):
    tr('MatEval Live 소재 모델 평가','MatEval Live materials model evaluation');
  languageButton.lang=tr('en','ko');
  languageButton.textContent=tr('English','한국어');
  languageButton.setAttribute('aria-label',tr('Switch to English','한국어로 전환'));
  reflectTheme();
});
languageButton.onclick=()=>{
  setLanguage(isEnglish()?'ko':'en');
  if(view==='detail')stageJob=null;
  render();
};
