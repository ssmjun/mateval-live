# 다른 모델을 쓰고 싶다면?

처음이라면 기본 모델 **CHGNet 0.3.0**을 쓰세요. Matbench 물성 예측과 산화물 예제의 안정성을 모두 평가할 수 있어요.

## Studio에서 모델 바꾸기

**실험 실행 → 모델**에서 **다른 모델 보기**를 누르세요. 가중치만 바꿀 때는 **체크포인트**를 여세요.

![Studio 모델 선택 화면. 오른쪽 위에 다른 모델 보기, 가운데에 체크포인트 목록, 아래에 파일 선택과 Hugging Face 링크 입력란이 있어요.](media/model-picker.png)

| 사용할 모델이나 파일 | 선택 방법 |
|---|---|
| CHGNet | **체크포인트**에서 `chgnet-0.3.0.safetensors` 또는 `chgnet-r2scan.safetensors`를 고르세요. |
| MACE 또는 MatterSim | **Discovery 전용**에서 고르세요. **설치 필요**가 보이면 [설치 안내](#설치와-다운로드)를 확인하세요. |
| 내 CHGNet 가중치 또는 원소 임베딩 | 파일을 하나씩 끌어 놓거나 **파일을 선택하세요** 버튼을 누르세요. |
| Hugging Face 공개 모델 | 주소를 붙여 넣고 **가져오기**를 누르세요. 목록이 나오면 파일 하나를 고르고 다시 누르세요. |
| `.pt` 파일 | 업로드는 **보관 전용**이에요(최대 512 MiB). 현재 모델은 그대로예요. [평가에 사용하기](model-setup.md#pt-파일로-평가하기) |
| 목록에 없는 모델 | 먼저 [서버에 모델을 등록하세요](model-setup.md#새-모델-등록하기). |

1. **장치**와 **평가 범위**를 확인하세요. 모델이 지원하지 않는 과제는 회색으로 표시돼요.
2. WBM을 작게 시작하려면 **WBM 평가 범위 → 산화물 예제**를 고르세요. [안정성 평가가 가능한 모델](#어떤-모델을-고를까)도 확인하세요.
3. **실행 요약**에서 과제와 물질 수를 확인하고 **평가 시작**을 누르세요.

## 어떤 모델을 고를까?

공개 모델 6종은 로그인이나 신청 없이 받을 수 있고, 모두 **WBM 구조 최적화**와 **MD 속도 측정**을 지원해요.

| 모델 | Matbench 물성 예측 | WBM 안정성 평가 |
|---|---|---|
| **CHGNet 0.3.0** | 지원 | 산화물 예제, 일부 직접 지정, 전체 |
| CHGNet r²SCAN | 지원 | 미지원 |
| MACE-MPA-0 Medium | 미지원 | 일부 직접 지정, 전체 |
| MACE-MP-0b3 Medium | 미지원 | 미지원 |
| MatterSim v1.0.0 1M | 미지원 | 미지원 |
| MatterSim v1.0.0 5M | 미지원 | 일부 직접 지정, 전체 |

MACE-MPA-0과 MatterSim 5M으로 안정성까지 보려면 [WBM 평가 범위](wbm.md)에서 **일부 직접 지정**이나 **전체**를 고르세요. **산화물 예제**에서는 구조만 평가해요.

<details>
<summary><strong>안정성 점수가 안 나오거나 지원 과제가 다른 이유</strong></summary>

- **Matbench**는 CHGNet 가중치를 고정한 채 물질의 특징을 추출하고, 각 폴드의 훈련 시료로 예측기를 새로 학습해요. MACE와 MatterSim은 구조 최적화와 MD용 ASE 계산기로 사용해요.
- **WBM 안정성**은 모델과 DFT의 에너지 기준이 맞을 때만 채점해요. MACE-MPA-0과 MatterSim 5M은 표본과 전체 평가에서 MP2020 보정을 적용해요. [에너지 기준](wbm.md#내-모델-연결)을 검증하지 않은 모델은 안정성 점수를 비워 둬요. 기준이 다른 총에너지를 그대로 비교하지 마세요.

CHGNet r²SCAN은 다른 DFT 조건으로 전이학습한 모델이에요. CHGNet 0.3.0과 구조나 특징을 비교해 보세요. MACE-MPA-0은 MPTrj와 sAlex로 학습해 MACE-MP-0b3와 학습 데이터가 달라요. MatterSim은 같은 구조로 1M과 5M의 실행 시간과 수렴 경로를 비교할 수 있어요.

</details>

## 설치와 다운로드

<details>
<summary><strong>CHGNet 가중치 준비하기</strong></summary>

Python 3.12 가상환경에서 [기본 설치](first-run.md#설치) 후 `python start.py`를 실행하면 두 모델이 모두 준비돼요. 가중치만 준비하려면 `python scripts/prepare_checkpoints.py`를 실행하세요. 과거 실험에 쓰인 CHGNet 0.2.0이 필요할 때만 `--include-legacy`를 추가하세요.

</details>

<details>
<summary><strong>MACE 또는 MatterSim 하나만 추가하기</strong></summary>

프로젝트 폴더에서 새 Python 3.12 가상환경을 열고 원하는 명령 **하나만** 실행하세요.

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
<summary><strong>한 화면에서 여섯 모델 모두 사용하기</strong></summary>

MACE와 MatterSim은 서로 다른 버전의 `e3nn`을 사용해요. `mace-torch==0.3.17`은 `e3nn==0.4.4`, `mattersim==1.2.5`는 `e3nn>=0.5.0`이 필요해요.

Linux의 Python 3.12 환경에서 가상환경 두 개를 만드세요. 기본 설치와 체크포인트 준비를 마쳤다면 첫 두 줄은 건너뛰세요.

```bash
python -m pip install -e ".[all]"
python scripts/prepare_checkpoints.py
python -m venv .venv-mace
.venv-mace/bin/python -m pip install -e ".[discovery-all,mace]"
python -m venv .venv-mattersim
.venv-mattersim/bin/python -m pip install -e ".[discovery-all,mattersim]"
```

두 환경을 Studio에 연결하세요. 원격 실행이라면 먼저 [SSH 포트 전달](first-run.md#원격-실행)을 설정하세요.

```bash
python -m matfm_live studio --models models.json --checkpoints checkpoints \
  --mace-python .venv-mace/bin/python \
  --mattersim-python .venv-mattersim/bin/python \
  --no-open --port 8765
```

터미널에 표시된 주소를 브라우저에서 여세요. Studio는 시작할 때 각 환경의 필수 패키지를 확인하고, 모델마다 별도 프로세스에서 한 번에 한 작업씩 실행해요. 결과는 같은 형식으로 저장해요.

- GPU를 쓰려면 각 환경에 서버와 호환되는 PyTorch를 설치하고 [CUDA 사용 여부](first-run.md#다른-환경)를 확인하세요.
- Discovery 5개 과제의 [실행 환경과 기준 데이터](discovery-extras.md)를 미리 확인하려면 `.venv-mace/bin/python -m matfm_live check-discovery` 또는 `.venv-mattersim/bin/python -m matfm_live check-discovery`를 실행하세요.

</details>

<details>
<summary><strong>다운로드 용량과 라이선스 확인하기</strong></summary>

Git 저장소에는 가중치가 없어요. MACE와 MatterSim은 첫 실행 때 공식 패키지가 가중치를 서버로 내려받아요. 패키지 설치 공간은 별도로 확보하세요.

| 모델 | 가중치와 저장 위치 | 배포 조건 |
|---|---|---|
| [CHGNet](https://github.com/CederGroupHub/chgnet) | 공식 패키지에 포함 | [라이선스](https://github.com/CederGroupHub/chgnet/blob/main/LICENSE) |
| [MACE](https://github.com/ACEsuit/mace-foundations#readme) | `medium-mpa-0`, `medium-0b3` 각각 약 79.5 MB · `~/.cache/mace` | [MIT](https://github.com/ACEsuit/mace-foundations/blob/main/LICENSE) |
| [MatterSim](https://github.com/microsoft/mattersim/blob/main/MODEL_CARD.md) | `mattersim-v1.0.0-1M.pth` 약 17.9 MB, `mattersim-v1.0.0-5M.pth` 약 91.2 MB · `~/.local/mattersim/pretrained_models` | [MIT](https://github.com/microsoft/mattersim/blob/main/LICENSE.txt) |

가중치와 관련 코드를 재배포할 때는 원 저작권과 라이선스 고지를 유지하세요.

</details>

<details>
<summary><strong>가중치 검증과 실험 재현 방법</strong></summary>

MACE와 MatterSim은 임의의 URL이나 가중치 파일을 지정할 수 없어요. 지정된 파일을 임시로 복사해 SHA-256이 [검증 목록](../examples/public_mlips.py)과 일치할 때만 불러와요. 다운로드가 실패하거나 값이 다르면 서버 터미널에서 캐시 파일을 확인하세요.

`manifest.json`에는 가중치 식별자와 SHA-256이 남아요. MACE와 MatterSim은 미리 정한 검증값을 기록하므로 실행 성공 여부도 확인하세요. 논문과 보고서에는 체크포인트 이름과 버전, 계산 장치, 구조 수와 평가 횟수를 기록하세요.

**확인한 범위**

- CPU에서 MACE와 MatterSim 네 모델로 각각 WBM 산화물 3개를 구조당 3회 평가했어요. 별도로 10원자 셀에서 예열 후 MD를 3스텝 실행했어요.
- 한 Studio에 두 환경을 연결한 뒤 각 모델로 WBM 구조 1개를 4회 평가하고 결과와 체크포인트 기록을 확인했어요.

모델을 불러와 계산하고 저장하는 과정만 확인했어요. 정확도나 속도 순위는 산출하지 않았어요.

</details>

## 파일을 추가할 때 문제가 생기면

<details>
<summary><strong>체크포인트가 목록에 안 보여요</strong></summary>

전송 중에는 진행률이, 완료 후에는 서버의 저장 경로가 보여요. CHGNet 가중치와 원소 임베딩은 검사를 통과하면 자동으로 선택돼요.

CHGNet은 전체 가중치를 담은 `.safetensors`(최대 8 MiB), 원소 임베딩은 전용 `.json`(최대 1 MiB)을 지원해요. 확장자만 바꿔서는 사용할 수 없어요.

서버에 직접 넣었다면 **새로고침**을 누른 뒤 [저장 폴더와 파일 형식](model-setup.md#서버에-파일-넣기)을 확인하세요.

</details>

<details>
<summary><strong>링크로 파일을 가져올 수 없어요</strong></summary>

- **가져오기 전 확인**이 보이면 [주소와 파일 형식](model-setup.md#공개-링크로-가져오기)을 확인하세요. 입력 중에는 외부로 요청을 보내지 않고, 토큰이 포함된 주소는 즉시 지워요.
- **가져오기 실패**가 보이면 파일 내용과 공개 여부를 확인하세요. 로그인 없이 내려받을 수 있는 파일만 지원해요.

Hugging Face 목록에 파일이 없으면 파일 주소를 직접 넣으세요. GitHub에서는 **Raw** 파일이나 릴리스 첨부 파일 주소를 사용하세요.

최근 링크는 같은 브라우저와 접속 주소에서 최대 5개까지 보여요. `×`로 링크를 지워도 서버의 파일은 남아요.

</details>

## UMA

[사용 승인](https://huggingface.co/facebook/UMA)을 받은 뒤 [서버에 UMA를 연결](model-setup.md#uma)하면 목록에서 선택할 수 있어요.
