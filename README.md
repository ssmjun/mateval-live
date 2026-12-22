# MatFM Live

Run materials benchmarks on your own machine. Inspect a task score, find the samples behind its errors, and replay crystal relaxation in 3D.

**체크포인트를 고르면 서버에서 평가하고 브라우저에서 과제 점수와 개별 물질의 오차를 함께 확인합니다.** 실행 중인 폴드와 구조 최적화 단계, 걸린 시간, 실패한 시료를 추적할 수 있습니다. 저장한 HTML은 서버 없이 다시 열 수 있습니다.

**실험 실행**에서 모델을 선택하고 **평가 결과**에서 점수를 확인하세요. **물질별 분석**에서 오류가 난 시료를 찾아 해당 폴드와 3D 구조를 다시 열 수 있습니다. 소요 시간과 리포트는 평가 결과 화면에 있습니다.

## 먼저 결과 둘러보기

[예제 리포트](https://raw.githubusercontent.com/ssmjun/matfm-live/main/docs/index.html)를 다운로드하고 브라우저에서 여세요. CHGNet으로 WBM 산화물 3개를 구조당 80회씩 실제 계산한 기록입니다. **물질별 분석**에서 `wbm-4-26499`를 검색한 뒤 3D 구조와 에너지 변화를 살펴보세요. 이 구조는 최종 안정성 판정이 DFT와 달라졌고 힘도 수렴하지 않았습니다. 오류를 설명하기 위해 고른 소규모 예시입니다.

## 로컬에서 첫 평가 실행하기

Python 3.12 가상환경을 권장합니다. 설치 과정에서 PyTorch와 CHGNet을 내려받습니다. Matbench 원자료와 평가 분할은 과제별로 처음 실행할 때 내려받습니다.

```bash
git clone https://github.com/ssmjun/matfm-live.git
cd matfm-live
python -m pip install -e ".[all]"
python scripts/prepare_checkpoints.py
python -m matfm_live studio --models models.json --checkpoints checkpoints
```

1. **실험 실행**에서 **CHGNet · 체크포인트**와 `chgnet-0.3.0.safetensors`를 고릅니다.
2. 기본 선택은 두 벤치마크와 강철 항복 강도입니다. **Matbench** 행을 펼치면 13개 과제 중 원하는 것을 고를 수 있습니다. 첫 실행은 WBM 구조 1개, 평가 80회를 권장합니다. 장치를 고르고 **평가 시작**을 누릅니다.
3. 진행 중인 단계와 과제별 점수를 확인합니다. **물질별 분석**에서 화학식이나 시료 ID를 검색하거나 오차가 큰 회귀 시료, 거짓 양성·음성, 미수렴 구조를 찾습니다. 시료를 누르면 해당 폴드 또는 구조로 이동합니다.
4. **이전 실행**으로 돌아가 결과를 재생합니다. `studio-runs/` 아래에 실행별 HTML, JSONL 이벤트, 점수와 시간 CSV, 환경과 가중치 식별 정보가 남습니다.

가벼운 CPU 예제만 필요하면 `python -m pip install -e ".[matbench]"`와 `python scripts/prepare_checkpoints.py --only composition`을 사용하세요. 조성 모델에서 두 가지 원소 임베딩을 같은 과제에 적용할 수 있습니다.

## 공개 모델로 시작하기

| 모델 | 준비 | 지원 범위 |
|---|---|---|
| CHGNet 0.3.0 | 위 준비 명령 | Matbench 특징 추출, WBM 구조·안정성, MD 속도 |
| CHGNet r²SCAN | 위 준비 명령 | Matbench 특징 추출, WBM 구조, MD 속도 |
| MACE-MPA-0 Medium · MACE-MP-0b3 Medium | 선택 설치 `mace` | WBM 구조, MD 속도 |
| MatterSim v1.0.0 1M · 5M | 선택 설치 `mattersim` | WBM 구조, MD 속도 |

[공개 모델 설치와 출처](docs/public-models.md)에서 여섯 가지를 한 화면에 연결하는 방법을 확인하세요. MACE와 MatterSim은 처음 실행할 때 공식 배포처에서 가중치를 받습니다. 로그인이나 사전 신청은 필요하지 않습니다. 각 모델의 원본 라이선스가 적용됩니다. 직접 연산에 쓰는 모델 파일은 이 저장소에 포함하지 않습니다.

## 연구실 GPU 서버에서 계산하고 노트북으로 보기

노트북에서 포트 전달을 켜고 서버에 로그인합니다. `user@server`는 개인 서버 계정으로 바꾸세요.

```bash
ssh -L 127.0.0.1:8765:127.0.0.1:8765 user@server
```

서버에서 위 설치와 예제 준비를 마친 뒤 프로젝트 폴더에서 실행합니다.

```bash
python -m matfm_live studio --models models.json --checkpoints checkpoints --no-open --port 8765
```

서버가 출력한 `http://127.0.0.1:8765/…` 전체 주소를 노트북 브라우저에서 엽니다. CUDA가 지원되는 서버 환경과 모델을 선택해야 GPU를 사용할 수 있습니다. 여러 연구원이 동시에 쓰면 계정별로 빈 포트와 각자의 `--out` 디렉터리를 쓰세요. 각 Studio는 한 번에 한 작업을 처리합니다. 계산 중에는 서버 프로세스를 유지하세요.

Studio는 개인용 로컬 서비스입니다. 주소에 접속용 난수가 포함됩니다. 주소를 공유하거나 서버를 인터넷에 직접 노출하지 마세요. 실행 기록에는 파일명과 시료별 정답이 포함될 수 있으니 공유 전 확인하세요.

## 우리 모델 추가하기

같은 모델 계열은 폴더에 호환 파일을 추가하면 됩니다. 목록은 5초마다 갱신됩니다. 파일을 전송하는 동안 이름 뒤에 `.part`를 붙이고 완료 후 최종 이름으로 변경하세요.

| 모델 | 경로 | 평가 방법 |
|---|---|---|
| CHGNet 0.3.0 · r²SCAN 호환 | `checkpoints/chgnet/*.safetensors` | WBM은 ASE로 구조 최적화. Matbench는 고정한 임베딩으로 각 훈련 폴드에서 별도 선형 예측기 학습 |
| 원소 임베딩 | `checkpoints/composition/*.json` | 원자 비율로 요약한 특징으로 훈련 폴드마다 ExtraTrees 학습 |
| 새 아키텍처 | `models.local.json`에 모듈과 폴더 등록 | 모델을 읽고 입력을 변환하는 Python 어댑터를 계열별로 한 번 작성 |

[체크포인트와 어댑터 작성법](docs/checkpoints.md)에서 등록 예시와 파일 형식을 확인하세요. 에너지·힘·응력만 제공하는 MLIP에는 구조 최적화를 연결할 수 있습니다. 밴드갭 등 다른 물성에는 그 과제를 예측하는 모델이 필요합니다. 가중치 파일과 연구 코드, 내부 설정, 평가 로그는 서버에 보관하세요. 서버에서 검토한 모듈만 등록하세요.

## 점수 읽는 법

| 범위 | 실행과 해석 |
|---|---|
| [Matbench v0.1](docs/matbench.md) | 13개 과제의 공식 5개 분할을 사용합니다. 회귀는 MAE, 분류는 ROC AUC를 폴드별로 계산합니다. 개별 시료는 정답과 예측값, 절대 오차 또는 오분류 여부를 표시합니다. |
| [Matbench Discovery 일부](docs/wbm.md) | WBM 산화물 96개 중 선택한 범위에서 구조 매칭, RMSD AUC, 수렴률을 계산합니다. 에너지 기준이 검증된 경우에만 안정성 F1과 에너지 MAE를 계산합니다. 이 표본으로 전체 리더보드 순위를 추정할 수 없습니다. |
| [MD 속도](docs/md.md) | 별도 적분에서 초/스텝과 총 경과 시간, 물리 시간을 나란히 표시합니다. 1 fs × 1,000스텝은 물리 시간 1 ps입니다. 최적화 반복에는 MD 시간이 없습니다. |
| [공개 모델 카드](docs/discovery_import.md) | 다른 모델이 공개한 지표를 참고용으로 읽습니다. 직접 실행하지 않은 과제는 미평가로 남습니다. |

체크포인트 선택 예제를 CPU에서 검증했습니다. 같은 CHGNet 가중치로 Matbench 5개 과제의 25개 폴드에서 예측 16,153건을 만들고 WBM 구조 3개를 평가했습니다. 과제별 예측기까지 포함한 결과입니다. 사전학습 자료와 평가 자료의 중복 가능성은 모델별로 검토하세요.

## 개발과 재현

```bash
python -m unittest discover -s tests -v
for script in matfm_live/static/*.js; do node --check "$script" || exit 1; done
```

[Studio 사용법](docs/studio.md) · [설계와 기록 형식](docs/design.md) · [공식 Matbench 도구로 재채점](docs/native.md)

WBM 예제는 Janosh Riebesell의 [Matbench Discovery 자료](https://doi.org/10.6084/m9.figshare.22715158.v42)를 선별·변환했습니다. [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)과 [원자료 출처 및 변경 내역](docs/wbm.md#데이터-출처와-공유)을 참조하세요. 예제 모델의 가중치는 포함하지 않습니다.
