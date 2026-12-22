# 첫 실험에서 오차가 큰 시료 찾기

CHGNet으로 강철 시료 312개의 항복 강도와 산화물 3개의 안정성을 예측합니다. 오차가 큰 강철 시료를 찾고, 산화물에 대한 모델의 안정성 예측이 바뀌는 순간을 3D로 살펴보세요.

- Studio를 열어 뒀다면 [평가 시작](#평가-시작)으로 이동하세요.
- 설치 없이 둘러보려면 [예제 결과](example.md)를 열어 보세요.
- 연구실 서버에서 계산한다면 [원격 실행](#원격-실행)을 참고하세요.

## 설치

처음이라면 [저장소 복제부터 시작하세요](../README.md#시작하기). **이미 복제했다면** 터미널에서 `matfm-live` 폴더를 열고 아래 명령을 실행하세요.

Linux에서 CPU를 쓰는 예제입니다. Conda가 Python 3.12를 별도로 설치합니다. venv나 GPU를 쓰려면 [다른 환경](#다른-환경)을 참고하세요.

```bash
conda create -n matfm-live python=3.12 pip &&
conda activate matfm-live &&
python -m pip install --no-cache-dir torch==2.13.0 --index-url https://download.pytorch.org/whl/cpu &&
python -m pip install --no-cache-dir -e ".[all]" &&
python start.py
```

처음 실행하면 기본 가중치를 준비한 뒤 브라우저가 열립니다. 계산 중에는 터미널을 열어 두세요. 설치가 중단되면 [오류별 해결 방법](#설치-오류)을 확인하세요.

## Studio 열기

설치는 한 번이면 충분해요. 다음부터는 Studio를 열 때마다 `matfm-live` 폴더에서 이 한 줄만 실행하세요.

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

## 평가 시작

**실험 실행**에서 아래와 같이 설정하세요. **실행 요약**에 산화물 예제 3개와 Matbench 1개 과제, 5개 폴드가 표시되면 **평가 시작**을 누르세요. 처음 실행할 때는 Matbench 데이터를 내려받습니다.

| 항목 | 선택할 값 |
|---|---|
| 모델 | **CHGNet 0.3.0** |
| 체크포인트 | `chgnet-0.3.0.safetensors` |
| 장치 | 위 예제에서는 **CPU**를 선택하세요. CUDA에는 [GPU용 PyTorch](#다른-환경)가 필요합니다. |
| 평가 범위 | **Matbench Discovery**와 **Matbench** 모두 선택 |
| Matbench | 목록을 펼쳐 **강철 항복 강도**만 선택 |
| WBM 평가 범위 | **산화물 예제** |
| 물질 수 | 3개 |
| 구조당 평가 횟수 | 80회 |
| MD 속도도 측정하기 | 선택 해제 |

체크포인트가 보이지 않으면 `checkpoints/chgnet/`에 파일이 있는지 확인하고 **새로고침**을 누르세요. 다른 모델로 바꾸려면 [모델 선택 방법](checkpoints.md)을 확인하세요.

벤치마크는 하나만 선택해도 됩니다. Studio에서 기본으로 선택되는 과제는 **WBM만**이고, WBM 평가 범위는 **전체**(256,963개)입니다. [일부 직접 지정과 전체 평가](wbm.md)는 WBM 데이터를 내려받으므로 저장 공간을 먼저 확인하세요.

## 강철 분석

1. **평가 결과 → 강철 항복 강도**에서 5개 폴드가 모두 끝났는지 확인하세요. MAE는 낮을수록 실험값에 가깝습니다.
2. **물질별 분석 → 큰 회귀 오차**를 선택하세요. 절대 오차가 큰 상위 5%의 시료가 표시됩니다.
3. 첫 행을 눌러 어느 폴드에서 실험값보다 얼마나 높거나 낮게 예측했는지 확인하세요.

CPU 예제의 평균 MAE는 **156.47 MPa**로, 2026년 12월 22일 기준 [예상 순위](ranking.md)는 **17개 중 16위**입니다. 고정한 CHGNet 특징과 각 훈련 폴드에서 학습한 선형 예측기를 함께 평가한 결과입니다.

## 산화물 분석

1. **물질별 분석 → 판정 불일치**로 좁힌 뒤 **DFT 불안정, 모델 안정**에 해당하는 `wbm-4-26499`를 여세요.
2. **최적화 경로 → 모델 ΔE**에서 70회와 71회를 비교하세요. DFT 기준은 불안정(+19.68 meV/atom)입니다. 모델 ΔE는 +3.79에서 −9.63 meV/atom으로 내려가며 이때 처음으로 모델 예측이 불안정에서 안정으로 바뀝니다.
3. **최대 힘**을 눌러 마지막 값도 확인하세요. 예제는 80회에 0.202 eV/Å로 수렴 기준 0.05 eV/Å를 넘었습니다. **예측 경로**를 재생하고 **DFT 구조**와 비교해 보세요.

**평가 결과 → 순위표 보기**에서 같은 산화물 3개로 비교한 순위를 확인하세요. 첫 평가 영상의 CHGNet은 **F1 0.6667로 58개 중 공동 52위**입니다.

예제에는 DFT와 모델 판정이 다른 사례를 살펴볼 수 있도록 고른 산화물이 들어 있습니다. 계산 환경에 따라 최적화 경로가 달라질 수 있고, 이 결과로 전체 Discovery 순위를 추정할 수 없습니다.

## 저장과 공유

- **내보내기 → 전체 HTML 리포트**로 저장하면 서버 없이 다시 볼 수 있습니다. 문제 시료만 공유하려면 **물질별 분석 → 필터 결과 CSV**를 선택하세요.
- **실험 실행 → 이전 실행 보기**에서 같은 기록을 다시 열 수 있습니다. **삭제**를 확인하면 선택한 실험의 결과 파일이 지워지고 체크포인트는 유지됩니다. 기본 저장 위치는 `studio-runs/<실행 ID>/`입니다. 점수는 `scores.csv`, 소요 시간은 `timing.csv`, 가중치와 환경은 `manifest.json`에서 확인하세요.

## 다른 환경

**venv**를 쓰려면 Python 3.12가 있는 Linux 또는 macOS에서 아래 명령을 실행하세요. macOS에서는 `--index-url https://download.pytorch.org/whl/cpu`만 생략하세요.

```bash
python3.12 -m venv .venv &&
.venv/bin/python -m pip install --no-cache-dir torch==2.13.0 --index-url https://download.pytorch.org/whl/cpu &&
.venv/bin/python -m pip install --no-cache-dir -e ".[all]" &&
.venv/bin/python start.py
```

다음부터는 `.venv/bin/python start.py`로 실행하세요.

**GPU**를 쓰려면 새 환경에서 CPU용 torch 설치 줄을 [PyTorch 공식 설치 도구](https://pytorch.org/get-started/locally/)에서 고른 CUDA용 명령으로 바꾸세요. 줄 끝의 `&&`는 유지하세요. venv에서는 설치와 확인 명령에 각각 `.venv/bin/python -m pip`와 `.venv/bin/python`을 사용하세요. GPU를 할당받은 터미널에서 아래 결과가 `True`이면 대시보드에서 **CUDA**를 선택할 수 있습니다.

```bash
python -c "import torch; print(torch.cuda.is_available())"
```

## 설치 오류

| 메시지 | 다음에 할 일 |
|---|---|
| `python3.12: command not found` 또는 `.venv/bin/activate` 없음 | 상단의 Conda 설치 방법을 사용하세요. `(base)`에서 패키지 설치를 계속하지 마세요. |
| `No space left on device` | 아래 명령으로 홈과 임시 폴더의 남은 공간, 파일 수 한도, pip 캐시 크기를 확인하세요. 공유 서버에서는 개인 저장 한도도 확인하세요. |
| `No module named 'safetensors'` | 앞선 설치가 완료됐는지 확인하세요. 중단됐다면 원인을 해결한 뒤 전용 환경을 활성화하고 실패한 설치 단계부터 재개하세요. |

```bash
df -h . "$HOME" "${TMPDIR:-/tmp}"
df -i . "$HOME" "${TMPDIR:-/tmp}"
python -m pip cache info
```

### 화면만 먼저 보기

Python 3.11 이상이면 `python start.py --models models.json`으로 기본 가중치 준비를 건너뛸 수 있습니다. 원격 접속에는 아래의 `--no-open --port 8765`를 덧붙이세요. 실제 평가에는 해당 모델의 패키지가 필요합니다.

## 원격 실행

본인 컴퓨터에 계산 환경이 있으면 이 단계는 생략하세요. 아래는 **공통 예시**입니다. `127.0.0.1`은 명령을 실행하는 각 컴퓨터 자신을 가리킵니다. `my-gpu`는 본인의 SSH 접속 별칭으로 교체하고 `8765`는 비어 있는 포트를 사용하세요.

먼저 노트북에서 서버로 연결합니다.

```bash
ssh -L 127.0.0.1:8765:127.0.0.1:8765 my-gpu
```

서버에서 위 설치를 마친 뒤 마지막 실행 명령에 아래 옵션을 붙이세요.

```bash
python start.py --no-open --port 8765 --out "$HOME/matfm-runs"
```

터미널에 표시된 전체 주소를 노트북에서 여세요. 실제 접속 주소는 공유하지 마세요. 여러 사람이 동시에 사용할 때는 각자 다른 포트를 쓰고 SSH 명령 두 곳과 Studio 명령의 포트를 일치시키세요.

## 다음 실험

- [다른 모델을 쓰고 싶다면?](checkpoints.md)
- [MD 실행 시간과 물리 시간 구분하기](md.md)

[README로 돌아가기](../README.md)
