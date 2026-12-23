# 첫 실험에서 오차가 큰 시료 찾기

CHGNet으로 **강철 시료 312개와 WBM 물질 3개**를 평가하고, 예측이 빗나간 시료를 찾아보세요.

## 설치

Linux 서버에서 NVIDIA GPU를 할당받은 터미널을 사용하세요. Studio는 CHGNet을 GPU(CUDA)로만 실행해요.

처음이라면 저장소를 복제하세요. 이미 복제했다면 `matfm-live` 폴더로 이동하세요.

```bash
git clone https://github.com/ssmjun/matfm-live.git
cd matfm-live
```

처음 한 번만 Python 3.12 환경을 만드세요. 환경을 활성화한 뒤 GPU 이름과 드라이버 버전을 확인하세요.

```bash
conda create -n matfm-live python=3.12 pip
conda activate matfm-live
nvidia-smi
```

`nvidia-smi`의 `CUDA Version`은 드라이버가 지원하는 최대 버전이에요. PyTorch의 CUDA 버전과 꼭 같을 필요는 없어요.

[PyTorch 설치 도구](https://pytorch.org/get-started/locally/)에서 **Stable → Linux → Pip → Python**을 선택하세요. **Compute Platform**에서 서버의 GPU와 드라이버가 지원하는 **CUDA** 버전을 고른 뒤, 표시된 설치 명령을 같은 터미널에서 실행하세요.

예를 들어 GPU와 드라이버가 **CUDA 13.0**을 지원하면 아래 명령으로 PyTorch를 설치할 수 있어요. 이미 설치 도구의 명령을 실행했다면 이 예시는 건너뛰세요.

```bash
python -m pip install --no-cache-dir torch --index-url https://download.pytorch.org/whl/cu130
```

같은 환경에서 Studio를 설치하고 PyTorch가 GPU를 인식하는지 확인하세요.

```bash
python -m pip install --no-cache-dir -e ".[all]" &&
python -c "import torch; print(torch.__version__, torch.version.cuda, torch.cuda.is_available())"
```

CUDA 버전과 `True`가 나오면 `python start.py`로 Studio를 여세요.

기본 가중치가 준비되면 브라우저가 열려요. 계산하는 동안 터미널은 열어 두세요.

## 평가 시작

**실험 실행 → 평가 범위**에서 두 벤치마크를 모두 켜고 각 카드에서 과제를 설정하세요.

| 설정 | 확인할 값 |
|---|---|
| 모델과 체크포인트 | **CHGNet 0.3.0** (`chgnet-0.3.0.safetensors`) |
| 장치 | GPU(CUDA)로 고정 |
| Discovery 과제 선택 | <strong>WBM만 (기본 2개)</strong> |
| WBM 평가 범위 | **물질 수**에 3 입력 (구조당 최대 500스텝) |
| 분자동역학(MD) 계산 속도 측정 | 끄기 |
| Matbench 과제 선택 | **강철 항복 강도**만 선택 |

**실행 요약**에 WBM 표본 3개와 Matbench 1개 과제, 5개 폴드가 보이면 **평가 시작**을 누르세요. 첫 실행 때는 표본이 작아도 WBM 원자료와 Matbench 데이터를 내려받아요.

체크포인트가 안 보이면 `checkpoints/chgnet/`에 파일이 있는지 확인하고 **새로고침**을 누르세요.

WBM 물질이 3개라 실행 중 **예상 MAE**는 표시되지 않아요. 계산이 끝나면 **평가 결과**를 여세요.

## 강철 분석

1. **평가 결과**에서 **강철 항복 강도**의 평균 절대 오차(MAE)를 보세요. 작을수록 실험값에 가까워요.
2. **평가 결과 → 결과 분석**에서 과제를 **강철 항복 강도**로 바꾸고 **취약점**을 고르세요. **먼저 확인할 시료**의 첫 ID를 눌러 오차가 가장 큰 시료의 폴드와 예측값을 확인하세요.
3. **물질별 분석 → 큰 회귀 오차**에서 절대 오차 상위 5%를 확인하세요.

기존에 CPU로 계산한 예제의 5개 폴드 평균 MAE는 **156.47 MPa**로, 2026년 12월 22일 기준 예상 순위는 17개 중 16위예요. 고정된 CHGNet 특징과 각 훈련 폴드에서 학습한 선형 예측기를 함께 평가한 점수예요.

## WBM 분석

1. **평가 결과 → Matbench Discovery → 물질별 분석**에서 물질 하나를 선택하세요.
2. **최적화 경로 → 모델 ΔE**에서 예측값이 0을 기준으로 어떻게 변하는지 보세요. 최종값이 0 이하면 안정, 0보다 크면 불안정으로 분류해요.
3. **최대 힘**에서 최종값이 수렴 기준인 0.05 eV/Å보다 작은지 확인하고, 재생 버튼을 눌러 모델의 최적화 과정과 오른쪽의 DFT 최종 구조를 비교하세요. 어느 쪽을 돌려도 함께 회전해요.

판정이 달라지는 사례를 보려면 HTML 데모의 **평가 결과 → 강철과 산화물 3개 → 물질별 분석**에서 `wbm-4-26499`를 여세요. 저장된 예제에서는 모델 ΔE가 70회차의 +3.79에서 71회차의 −9.63 meV/atom으로 바뀌어요. DFT는 불안정으로 판정한 물질이에요.

## 저장과 공유

| 하려는 일 | 누를 곳 |
|---|---|
| 서버 없이 결과 다시 보기 | **내보내기 → 전체 HTML 리포트** |
| 고른 시료만 공유하기 | **물질별 분석 → 필터 결과 CSV** |
| Studio에서 기록 다시 열기 | **실험 실행 → 이전 실행 보기 → 결과 열기** |

`studio-runs/<실행 ID>/`에서 점수(`scores.csv`), 소요 시간(`timing.csv`), 가중치 정보와 환경(`manifest.json`)을 확인하세요. **삭제**를 확인하면 해당 실행의 결과 파일은 영구 삭제되고 체크포인트는 남아요.

## 다음 실험

1. **평가 결과 → 결과 분석**에서 **강철 항복 강도**를 고르세요.
2. **모델 비교 → 현재 실행을 기준으로 고정**을 누르세요.
3. **실험 실행 → 모델**에서 **CHGNet r²SCAN**을 고르고 같은 조건으로 다시 평가하세요.
4. 두 번째 평가가 끝나면 **모델 비교**에서 강철 시료별 오차가 어떻게 달라졌는지 확인하세요.

## Studio 열기

다음부터는 `matfm-live` 폴더에서 이 한 줄만 실행하세요.

```bash
conda activate matfm-live && python start.py
```

<details>
<summary>최신 버전으로 업데이트하려면</summary>

위에서 만든 Conda 환경에서 다음 명령을 실행하세요.

```bash
git pull --ff-only &&
python -m pip install --no-cache-dir -e ".[all]" &&
python start.py
```

</details>

## 다른 환경

**venv**를 사용하려면 Conda 환경을 만드는 대신 아래 명령을 실행하세요. 활성화한 환경에서 위와 같은 순서로 CUDA용 PyTorch와 Studio를 설치하세요.

```bash
python3.12 -m venv .venv &&
source .venv/bin/activate
```

다음부터는 `.venv/bin/python start.py`로 실행하세요.

**CPU만 사용한다면** Studio에서 원소 임베딩처럼 CPU 전용인 모델을 고르세요. CHGNet은 [WBM 명령줄 예제](wbm.md)에서 `--device cpu`로 실행할 수 있어요.

## 설치 오류

| 메시지 | 다음에 할 일 |
|---|---|
| `+cpu` 또는 `None False` | 현재 PyTorch가 CUDA를 지원하지 않아요. 아래 **CPU용 PyTorch 교체** 절차를 따르세요. |
| CUDA 버전과 `False` | 같은 터미널에서 `nvidia-smi`로 GPU와 드라이버를 확인하세요. 공유 서버라면 GPU 할당과 `CUDA_VISIBLE_DEVICES`도 확인하세요. |
| `python3.12: command not found` 또는 `.venv/bin/activate` 없음 | Conda로 Python 3.12 환경을 만드세요. `(base)`에서 패키지 설치를 계속하지 마세요. |
| `No space left on device` | 아래에서 설치 폴더와 임시 폴더의 여유 공간, 파일 수 한도, pip 캐시 크기를 확인하세요. 공유 서버에서는 개인 저장 한도도 확인하세요. |
| `No module named 'safetensors'` | 설치가 중단됐다면 원인을 해결한 뒤 전용 환경을 활성화하고 실패한 단계부터 재개하세요. |

### CPU용 PyTorch 교체

Studio를 종료하고 모델을 실행하던 가상환경을 활성화하세요. CPU용 PyTorch가 CHGNet의 버전 조건을 충족하면 Studio를 다시 설치해도 CPU용이 그대로 남아요.

먼저 설치 공간을 확인하세요.

```bash
python -m pip cache info
df -h "$HOME" "$(python -c 'import sys; print(sys.prefix)')" "${TMPDIR:-/tmp}"
df -i "$HOME" "$(python -c 'import sys; print(sys.prefix)')" "${TMPDIR:-/tmp}"
```

공간이 부족할 때만 pip 캐시를 비우세요. 같은 경로를 쓰는 모든 환경의 다운로드와 휠 캐시가 지워져요. 설치된 패키지, 체크포인트, WBM 데이터는 유지돼요. 캐시와 가상환경이 서로 다른 디스크에 있다면 설치 공간은 늘지 않을 수 있어요.

```bash
python -m pip cache purge
df -h "$(python -c 'import sys; print(sys.prefix)')" "${TMPDIR:-/tmp}"
```

위의 PyTorch 설치 도구에서 GPU와 드라이버에 맞는 CUDA 버전을 고르세요. 표시된 명령에서 `install` 뒤에 `--force-reinstall --no-cache-dir` 옵션을 추가한 뒤 같은 환경에서 실행하세요.

`python -m pip check`로 패키지 호환성을 확인한 뒤 위의 GPU 확인 명령을 다시 실행하세요. CUDA 버전과 `True`가 나오면 `python start.py`로 Studio를 다시 여세요.

### 화면만 먼저 보기

Python 3.11 이상이면 `python start.py --models models.json`으로 기본 가중치 준비를 건너뛸 수 있어요. 원격 접속에는 `--no-open --port 8765`를 덧붙이세요. 실제 평가에는 해당 모델의 패키지가 필요해요.

## 원격 실행

서버에서 계산할 때만 설정하세요. `my-gpu`는 본인의 SSH 접속 별칭으로 바꾸고 `8765`는 비어 있는 포트를 쓰세요. `127.0.0.1`은 명령을 실행하는 각 컴퓨터 자신을 가리켜요.

**노트북**에서 서버에 연결하세요.

```bash
ssh -L 127.0.0.1:8765:127.0.0.1:8765 my-gpu
```

**서버**에서는 설치 후 `python start.py` 대신 아래 명령을 실행하세요.

```bash
python start.py --no-open --port 8765 --out "$HOME/matfm-runs"
```

**노트북 브라우저**에서 터미널에 표시된 전체 주소를 여세요. 접속 주소는 공유하지 마세요. 여러 사람이 동시에 쓸 때는 각자 다른 포트를 정하고, SSH 명령 두 곳과 Studio 명령에 같은 번호를 넣으세요.
