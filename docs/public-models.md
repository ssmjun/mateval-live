# 공개 모델을 한 화면에서 사용하기

CHGNet, MACE와 MatterSim은 별도 계정, 토큰, 연구용 신청 없이 받을 수 있습니다. 모델마다 원본 사용 조건은 유지됩니다. 예제는 가중치를 Git에 올리지 않고 서버에서 설치 또는 다운로드합니다.

## 어떤 모델을 고를까?

| 모델 | 처음 시도할 때 | 가중치 출처와 조건 |
|---|---|---|
| CHGNet 0.3.0 | 같은 파일로 Matbench와 WBM 구조·안정성까지 확인 | [CHGNet 내장 모델](https://github.com/CederGroupHub/chgnet) · [배포 조건](https://github.com/CederGroupHub/chgnet/blob/main/LICENSE) |
| CHGNet r²SCAN | 다른 DFT 계산 수준으로 전이학습한 모델에서 구조와 특징 비교 | [CHGNet 내장 모델](https://github.com/CederGroupHub/chgnet) · [배포 조건](https://github.com/CederGroupHub/chgnet/blob/main/LICENSE) |
| MACE-MPA-0 Medium | MPTrj와 sAlex로 학습한 포텐셜의 원자·셀 완화 | [ACEsuit 모델 목록 및 MIT 표기](https://github.com/ACEsuit/mace-foundations#readme) |
| MACE-MP-0b3 Medium | 다른 학습 데이터와 버전의 MACE 비교 | [ACEsuit 모델 목록 및 MIT 표기](https://github.com/ACEsuit/mace-foundations#readme) |
| MatterSim v1.0.0 1M | 속도를 우선하는 짧은 실험 | [Microsoft 모델 카드 · MIT](https://github.com/microsoft/mattersim/blob/main/MODEL_CARD.md) |
| MatterSim v1.0.0 5M | 같은 구조에서 큰 모델과 1M의 수렴 경로 비교 | [Microsoft 모델 카드 · MIT](https://github.com/microsoft/mattersim/blob/main/MODEL_CARD.md) |

CHGNet 예제는 같은 체크포인트로 Matbench에서 고정 특징을 추출한 뒤 각 폴드의 훈련 시료로 물성 예측기를 학습합니다. MACE와 MatterSim은 ASE 계산기로 연결되어 WBM과 MD를 지원합니다. 각 모델에서 선택할 수 있는 범위는 다음과 같습니다.

| 모델 | Matbench 물성 예측기 | WBM 구조 | WBM 안정성 |
|---|---|---|---|
| CHGNet 0.3.0 | 고정 특징 + 폴드별 학습 | 지원 | 예제·표본·전체 |
| CHGNet r²SCAN | 고정 특징 + 폴드별 학습 | 지원 | 미지원 |
| MACE-MPA-0 Medium · MatterSim 5M | 미지원 | 지원 | 표본·전체에서 MP2020 보정 |
| MACE-MP-0b3 Medium · MatterSim 1M | 미지원 | 지원 | 미지원 |

[에너지 기준](wbm.md#내-모델-연결)을 검증하지 않은 계산기의 안정성 점수는 비워 둡니다. 서로 다른 전자구조 계산 수준에서 얻은 총에너지를 그대로 비교하지 마세요.

## 필요한 모델만 설치하기

저장소 루트에서 Python 3.12 가상환경을 사용하세요. 기본 설치 `.[all]`과 `python scripts/prepare_checkpoints.py`로 CHGNet 두 가지가 준비됩니다. CHGNet 0.2.0은 과거 실험 재현용 옵션입니다.

MACE나 MatterSim을 하나만 추가한다면 새 가상환경에서 다음 두 명령 중 원하는 것 하나를 실행하세요.

```bash
python -m pip install -e ".[all,mace]"
```

```bash
python -m pip install -e ".[all,mattersim]"
```

서버를 다시 시작한 뒤 **실험 실행 → 다른 모델 보기 → Discovery 전용**에서 MACE나 MatterSim을 고르세요. CHGNet r²SCAN은 기본 CHGNet의 **체크포인트**에서 선택합니다. 설치하지 않은 계열에는 설치 안내가 표시됩니다.

## 한 대시보드에서 6개 모델 모두 선택하기

`mace-torch==0.3.17`은 `e3nn==0.4.4`를 사용하고 `mattersim==1.2.5`는 `e3nn>=0.5.0`을 요구합니다. 두 런타임을 분리하고 Studio가 모델별 Python을 선택하도록 구성합니다. 아래는 Linux 서버의 예입니다. 기본 환경 설치를 마쳤다면 첫 두 줄을 생략하세요.

```bash
python -m pip install -e ".[all]"
python scripts/prepare_checkpoints.py
python -m venv .venv-mace
.venv-mace/bin/python -m pip install -e ".[discovery,mace]"
python -m venv .venv-mattersim
.venv-mattersim/bin/python -m pip install -e ".[discovery,mattersim]"
```

설치 후 아래 명령으로 실행합니다. 노트북에서 접속하려면 [SSH 포트 전달](first-run.md#원격-실행)을 사용하세요.

```bash
python -m matfm_live studio --models models.json --checkpoints checkpoints \
  --mace-python .venv-mace/bin/python \
  --mattersim-python .venv-mattersim/bin/python \
  --no-open --port 8765
```

서버 시작 시 각 Python의 기본 의존성을 확인합니다. GPU 실행 전 각 환경에 서버와 호환되는 PyTorch를 설치하고 CUDA 사용 가능 여부를 확인하세요. 한 번에 한 작업을 실행합니다. 각 실행기는 모델을 별도 프로세스로 로드하고 같은 형식으로 결과를 저장합니다.

## 다운로드 및 재현

- MACE는 공식 SDK의 `medium-mpa-0`와 `medium-0b3`를 사용합니다. 두 파일은 각각 약 79.5 MB입니다. MatterSim은 `mattersim-v1.0.0-1M.pth`와 `mattersim-v1.0.0-5M.pth`를 사용하며 약 17.9 MB와 91.2 MB입니다. 패키지 설치 용량은 별도입니다.
- 처음 실행할 때 SDK가 파일을 받습니다. 기본 캐시는 MACE의 경우 `~/.cache/mace`, MatterSim의 경우 `~/.local/mattersim/pretrained_models`입니다. 가중치는 [검증 목록](../examples/public_mlips.py)의 SHA-256과 일치하는 임시 사본만 로더에 전달합니다. 다운로드 오류나 해시 불일치가 발생하면 서버 터미널에서 해당 캐시 파일을 확인하세요.
- `manifest.json`에는 선택 시점의 가중치 식별자와 SHA-256을 기록합니다. 공개 모델은 기대하는 해시를 기록하므로 실행 성공 여부도 함께 확인하세요. 별도 서버 입력으로 임의의 URL이나 모델 파일을 받지 않습니다.
- 논문과 보고서에는 체크포인트 이름과 버전, 계산 장치, 구조 수와 평가 횟수를 기록하세요. 가중치 또는 관련 코드를 재배포할 때는 원 저작권과 라이선스 고지를 유지하세요. [MACE 라이선스](https://github.com/ACEsuit/mace-foundations/blob/main/LICENSE) · [MatterSim 라이선스](https://github.com/microsoft/mattersim/blob/main/LICENSE.txt)

## 검증 범위

CPU에서 각 추가 MACE·MatterSim 체크포인트로 WBM 산화물 3개를 구조당 3회 평가하고, 별도 10원자 MD에서 예열 후 3스텝을 실행했습니다. 이어서 한 Studio에서 각 계열의 실행 환경을 지정하고 4개 모델 모두 WBM 1개씩을 4회 평가해 결과와 체크포인트 기록을 확인했습니다. 이 검사는 로딩과 실행 경로를 확인하는 용도입니다. 정확도나 속도 순위는 산출하지 않았습니다.
