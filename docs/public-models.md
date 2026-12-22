# 공개 모델 6종 중에서 고르기

처음이라면 기본 모델인 **CHGNet 0.3.0**을 그대로 쓰세요. Matbench 물성 예측과 산화물 예제의 안정성 평가를 모두 해볼 수 있어요.

## Studio에서 모델 바꾸기

1. **실험 실행**에서 모델을 고르세요.
   - **CHGNet**은 **체크포인트**에서 `chgnet-0.3.0.safetensors` 또는 `chgnet-r2scan.safetensors`를 선택하세요.
   - **MACE**와 **MatterSim**은 **다른 모델 보기 → Discovery 전용**에 있어요. **설치 필요**가 보이면 아래 설치 안내를 펼쳐 보세요.
2. 장치와 평가 범위를 확인한 뒤 **평가 시작**을 누르세요.

여섯 모델 모두 계정이나 토큰, 별도 신청 없이 받을 수 있어요. 직접 학습한 모델은 [내 체크포인트 연결하기](checkpoints.md)를 참고하세요.

## 어떤 모델을 고를까?

여섯 모델 모두 **WBM 구조 최적화**와 **MD 속도 측정**을 지원해요. 물성 예측과 안정성 평가는 아래 표에서 확인하세요.

| 모델 | Matbench 물성 예측 | WBM 안정성 평가 |
|---|---|---|
| **CHGNet 0.3.0** | 지원 | 산화물 예제, 일부 직접 지정, 전체 |
| CHGNet r²SCAN | 지원 | 미지원 |
| MACE-MPA-0 Medium | 미지원 | 일부 직접 지정, 전체 |
| MACE-MP-0b3 Medium | 미지원 | 미지원 |
| MatterSim v1.0.0 1M | 미지원 | 미지원 |
| MatterSim v1.0.0 5M | 미지원 | 일부 직접 지정, 전체 |

MACE-MPA-0과 MatterSim 5M은 산화물 예제에서 구조만 평가해요. **안정성까지 보려면** [WBM 평가 범위](wbm.md)에서 **일부 직접 지정**이나 **전체**를 고르세요.

<details>
<summary><strong>모델별로 평가 범위가 다른 이유</strong></summary>

- **Matbench**에서 CHGNet은 물질의 특징을 추출합니다. CHGNet 가중치는 고정하고, 각 폴드의 훈련 시료로 물성 예측기를 새로 학습합니다. Studio에서 MACE와 MatterSim은 구조 최적화와 MD용 ASE 계산기로 사용합니다.
- **WBM 안정성**은 모델의 에너지를 DFT와 같은 기준으로 비교할 수 있을 때만 채점합니다. MACE-MPA-0과 MatterSim 5M에는 표본과 전체 평가에서 MP2020 보정을 적용합니다. [에너지 기준](wbm.md#내-모델-연결)을 검증하지 않은 모델은 안정성 점수를 비워 둡니다. 서로 다른 계산 기준의 총에너지는 그대로 비교하지 마세요.

CHGNet r²SCAN은 다른 DFT 계산 조건으로 전이학습한 모델입니다. CHGNet 0.3.0과 구조나 특징을 비교해 보세요. MACE-MPA-0은 MPTrj와 sAlex로 학습해 MACE-MP-0b3와 학습 데이터가 다릅니다. MatterSim은 같은 구조로 1M과 5M의 실행 시간과 수렴 경로를 비교할 수 있습니다.

</details>

## 설치와 다운로드

<details>
<summary><strong>CHGNet만 쓰거나 MACE와 MatterSim 중 하나를 추가하려면</strong></summary>

프로젝트 폴더에서 Python 3.12 가상환경을 사용하세요. [기본 설치](first-run.md#설치) 후 `python start.py`를 실행하면 CHGNet 두 모델이 준비됩니다. 가중치만 따로 준비하려면 `python scripts/prepare_checkpoints.py`를 실행하세요. CHGNet 0.2.0은 이전 실험을 재현할 때만 `--include-legacy`로 추가합니다.

MACE 또는 MatterSim을 추가할 때는 새 가상환경에서 원하는 명령 **하나만** 실행하세요.

**MACE**

```bash
python -m pip install -e ".[all,mace]"
```

**MatterSim**

```bash
python -m pip install -e ".[all,mattersim]"
```

설치한 환경에서 `python start.py`로 Studio를 다시 시작하세요.

</details>

<details>
<summary><strong>한 화면에서 6개 모델을 모두 선택하려면</strong></summary>

MACE와 MatterSim은 서로 다른 버전의 `e3nn`이 필요합니다. `mace-torch==0.3.17`은 `e3nn==0.4.4`를, `mattersim==1.2.5`는 `e3nn>=0.5.0`을 사용합니다.

Linux에서 Python 3.12 환경을 연 뒤 아래처럼 가상환경 두 개를 만드세요. 기본 설치와 체크포인트 준비를 마쳤다면 첫 두 줄은 건너뛰세요.

```bash
python -m pip install -e ".[all]"
python scripts/prepare_checkpoints.py
python -m venv .venv-mace
.venv-mace/bin/python -m pip install -e ".[discovery-all,mace]"
python -m venv .venv-mattersim
.venv-mattersim/bin/python -m pip install -e ".[discovery-all,mattersim]"
```

5개 과제를 모두 실행할 때는 모델별 환경에서 `.venv-mace/bin/python -m matfm_live check-discovery` 또는 `.venv-mattersim/bin/python -m matfm_live check-discovery`로 [계산 환경과 기준 데이터](discovery-extras.md)를 확인할 수 있어요.

아래 명령으로 Studio에 두 환경의 Python 경로를 알려 주세요. 노트북에서 계산 서버에 접속한다면 먼저 [SSH 포트 전달](first-run.md#원격-실행)을 설정하세요.

```bash
python -m matfm_live studio --models models.json --checkpoints checkpoints \
  --mace-python .venv-mace/bin/python \
  --mattersim-python .venv-mattersim/bin/python \
  --no-open --port 8765
```

Studio가 시작하면서 각 환경의 필수 패키지를 확인합니다. GPU를 쓰려면 각 환경에 서버와 호환되는 PyTorch를 설치하고 [CUDA 사용 여부](first-run.md#다른-환경)를 확인하세요.

한 번에 한 작업만 실행합니다. 각 모델은 별도 프로세스에서 불러오며 결과는 같은 형식으로 저장합니다.

</details>

<details>
<summary><strong>다운로드 용량과 라이선스 확인하기</strong></summary>

Git 저장소에는 가중치가 포함되어 있지 않습니다. CHGNet은 설치한 패키지에 가중치가 들어 있습니다. MACE와 MatterSim은 처음 실행하면 공식 패키지가 가중치를 서버에 내려받습니다.

아래 용량은 가중치 기준입니다. 패키지 설치 공간은 별도로 필요합니다.

- **CHGNet**은 [공식 패키지](https://github.com/CederGroupHub/chgnet)의 내장 모델을 사용합니다. [배포 조건](https://github.com/CederGroupHub/chgnet/blob/main/LICENSE)을 확인하세요.
- **MACE**의 `medium-mpa-0`와 `medium-0b3`는 각각 약 79.5 MB입니다. 기본 저장 위치는 `~/.cache/mace`입니다. [공식 모델 목록](https://github.com/ACEsuit/mace-foundations#readme)과 [MIT 라이선스](https://github.com/ACEsuit/mace-foundations/blob/main/LICENSE)를 확인하세요.
- **MatterSim**의 `mattersim-v1.0.0-1M.pth`는 약 17.9 MB, `mattersim-v1.0.0-5M.pth`는 약 91.2 MB입니다. 기본 저장 위치는 `~/.local/mattersim/pretrained_models`입니다. [Microsoft 모델 카드](https://github.com/microsoft/mattersim/blob/main/MODEL_CARD.md)와 [MIT 라이선스](https://github.com/microsoft/mattersim/blob/main/LICENSE.txt)를 확인하세요.

가중치와 관련 코드를 재배포할 때는 원 저작권과 라이선스 고지를 유지하세요.

</details>

<details>
<summary><strong>가중치 검증과 실험 재현 방법</strong></summary>

MACE와 MatterSim은 지정된 파일만 불러옵니다. 이 모델을 선택할 때 임의의 URL이나 가중치 파일을 지정할 수 없습니다. 파일을 임시로 복사하고 SHA-256 값이 [검증 목록](../examples/public_mlips.py)과 일치할 때만 모델을 불러옵니다. 다운로드가 실패하거나 값이 다르면 서버 터미널에서 해당 캐시 파일을 확인하세요.

`manifest.json`에는 선택한 가중치의 식별자와 SHA-256 값이 기록됩니다. MACE와 MatterSim은 미리 정한 검증값을 기록하므로 실행이 성공했는지도 함께 확인하세요. 논문과 보고서에는 체크포인트 이름과 버전, 계산 장치, 구조 수와 평가 횟수를 기록하세요.

**직접 확인한 범위**

1. CPU에서 MACE와 MatterSim 네 모델로 각각 WBM 산화물 3개를 구조당 3회 평가했습니다. 별도로 10원자 셀에서 예열 후 MD를 3스텝 실행했습니다.
2. 한 Studio에 두 실행 환경을 연결했습니다. 네 모델로 각각 WBM 구조 1개를 4회 평가하고 결과와 체크포인트 기록을 확인했습니다.

이 검사는 모델을 불러와 계산하고 저장하는 과정만 확인했습니다. 정확도나 속도 순위는 산출하지 않았습니다.

</details>
