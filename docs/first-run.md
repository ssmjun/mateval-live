# 첫 실험에서 오차가 큰 시료 찾기

CHGNet으로 **강철 312개와 산화물 3개**를 평가하고, 예측이 빗나간 시료를 찾아보세요.

## 설치

Linux에서 Conda와 CPU를 사용하는 예제예요. 이미 Studio가 열려 있다면 설치는 건너뛰세요.

처음이라면 저장소를 복제하세요. 이미 복제했다면 `matfm-live` 폴더로 이동하세요.

```bash
git clone https://github.com/ssmjun/matfm-live.git
cd matfm-live
```

처음 한 번만 Python 3.12 환경을 만들고 Studio를 여세요.

```bash
conda create -n matfm-live python=3.12 pip &&
conda activate matfm-live &&
python -m pip install --no-cache-dir torch==2.13.0 --index-url https://download.pytorch.org/whl/cpu &&
python -m pip install --no-cache-dir -e ".[all]" &&
python start.py
```

기본 가중치가 준비되면 브라우저가 열려요. 계산하는 동안 터미널은 열어 두세요.

## 평가 시작

**실험 실행**에서 아래 값을 고르세요. **WBM 평가 범위**의 기본값은 <strong>전체 (256,963개)</strong>예요. 이 실험에서는 **산화물 예제**로 바꾸세요.

| 설정 | 선택할 값 |
|---|---|
| 모델 · 체크포인트 | **CHGNet 0.3.0** · `chgnet-0.3.0.safetensors` |
| 장치 | **CPU** |
| 평가 범위 | **Matbench Discovery**와 **Matbench** 둘 다 체크 |
| Matbench | 목록을 펼쳐 **강철 항복 강도**만 체크 |
| Discovery 과제 선택 | **WBM만 (기본 2개)** |
| WBM 평가 범위 | **산화물 예제** · **물질 수** 3개 · **구조당 평가 횟수** 80회 |
| MD 속도도 측정하기 | 체크 해제 |

**실행 요약**에 **산화물 예제 3개**와 **Matbench 1개 과제, 5개 폴드**가 보이면 **평가 시작**을 누르세요. 처음에는 Matbench 데이터를 내려받아요.

- 체크포인트가 안 보이면 `checkpoints/chgnet/`에 파일이 있는지 확인하고 **새로고침**을 누르세요.
- **일부 직접 지정**이나 **전체**를 선택하면 WBM 원자료를 내려받으니 저장 공간을 먼저 확인하세요.

이 예제는 산화물이 3개라 실행 중 **예상 MAE**가 표시되지 않아요. 계산이 끝나면 **평가 결과**를 여세요.

## 강철 분석

1. **평가 결과**에서 **강철 항복 강도**의 평균 절대 오차(MAE)를 보세요. 작을수록 실험값에 가까워요.
2. **평가 결과 → 결과 분석**에서 과제를 **강철 항복 강도**로 바꾸고 **취약점**을 고르세요. **먼저 확인할 시료**의 첫 ID를 눌러 오차가 가장 큰 시료의 폴드와 예측값을 확인하세요.
3. **물질별 분석 → 큰 회귀 오차**에서 절대 오차 상위 5%를 확인하세요.

CPU 예제의 5개 폴드 평균 MAE는 **156.47 MPa**로, 2026년 12월 22일 기준 예상 순위는 17개 중 16위예요. 고정된 CHGNet 특징과 각 훈련 폴드에서 학습한 선형 예측기를 함께 평가한 점수예요.

## 산화물 분석

1. **물질별 분석 → 판정 불일치**에서 **DFT 판단: 불안정, 모델 판단: 안정**을 누르고 `wbm-4-26499`를 여세요.
2. **최적화 경로 → 모델 ΔE**에서 그래프 아래 **71회차**를 누르세요. 70회(+3.79)에서 71회(−9.63)로 넘어갈 때 모델의 예측이 불안정에서 안정으로 바뀌어요. DFT 계산에 따르면 이 물질은 불안정해요(+19.68 meV/atom).
3. **최대 힘**에서 마지막 80회 값을 보세요. 예제의 0.202 eV/Å는 수렴 기준 0.05 eV/Å보다 커요. **예측 경로**를 재생한 뒤 **DFT 구조**와 비교해 보세요.

**평가 결과 → Matbench Discovery → 순위표 보기**에서 **표본 순위**를 확인하세요. CPU 예제의 CHGNet은 산화물 3개에서 **F1 0.6667로 58개 중 공동 52위**예요. 계산 환경에 따라 최적화 경로는 달라질 수 있어요. 판정이 다른 사례를 보려고 고른 표본이라 전체 Discovery 순위를 추정하기는 어려워요.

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
3. **실험 실행 → 모델 → 체크포인트**에서 가중치만 바꾸고 같은 조건으로 다시 평가하세요.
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

**venv**를 쓰려면 Python 3.12가 있는 Linux 또는 macOS에서 아래 명령을 실행하세요. macOS에서는 `--index-url https://download.pytorch.org/whl/cpu`만 생략하세요.

```bash
python3.12 -m venv .venv &&
.venv/bin/python -m pip install --no-cache-dir torch==2.13.0 --index-url https://download.pytorch.org/whl/cpu &&
.venv/bin/python -m pip install --no-cache-dir -e ".[all]" &&
.venv/bin/python start.py
```

다음부터는 `.venv/bin/python start.py`로 실행하세요.

**GPU**를 쓰려면 새 환경에서 CPU용 torch 설치 줄을 [PyTorch 공식 설치 도구](https://pytorch.org/get-started/locally/)에서 고른 CUDA용 명령으로 바꾸세요. 줄 끝의 `&&`는 유지하세요. venv에서는 설치와 확인 명령에 각각 `.venv/bin/python -m pip`와 `.venv/bin/python`을 사용하세요.

GPU를 할당받은 터미널에서 아래 결과가 `True`이면 Studio에서 장치를 **CUDA**로 바꾸세요.

```bash
python -c "import torch; print(torch.cuda.is_available())"
```

## 설치 오류

| 메시지 | 다음에 할 일 |
|---|---|
| `python3.12: command not found` 또는 `.venv/bin/activate` 없음 | Conda로 Python 3.12 환경을 만드세요. `(base)`에서 패키지 설치를 계속하지 마세요. |
| `No space left on device` | 아래 명령으로 홈과 임시 폴더의 남은 공간, 파일 수 한도, pip 캐시 크기를 확인하세요. 공유 서버에서는 개인 저장 한도도 확인하세요. |
| `No module named 'safetensors'` | 설치가 중단됐다면 원인을 해결한 뒤 전용 환경을 활성화하고 실패한 단계부터 재개하세요. |

```bash
df -h . "$HOME" "${TMPDIR:-/tmp}"
df -i . "$HOME" "${TMPDIR:-/tmp}"
python -m pip cache info
```

### 화면만 먼저 보기

Python 3.11 이상이면 `python start.py --models models.json`으로 기본 가중치 준비를 건너뛸 수 있어요. 원격 접속에는 `--no-open --port 8765`를 덧붙이세요. 실제 평가에는 해당 모델의 패키지가 필요해요.

## 원격 실행

서버에서 계산할 때만 설정하세요. `my-gpu`는 본인의 SSH 접속 별칭으로 바꾸고 `8765`는 비어 있는 포트를 쓰세요. `127.0.0.1`은 명령을 실행하는 각 컴퓨터 자신을 가리켜요.

**노트북**에서 서버에 연결하세요.

```bash
ssh -L 127.0.0.1:8765:127.0.0.1:8765 my-gpu
```

**서버**에서는 설치 명령의 마지막 줄인 `python start.py` 대신 아래 명령을 실행하세요.

```bash
python start.py --no-open --port 8765 --out "$HOME/matfm-runs"
```

**노트북 브라우저**에서 터미널에 표시된 전체 주소를 여세요. 접속 주소는 공유하지 마세요. 여러 사람이 동시에 쓸 때는 각자 다른 포트를 정하고, SSH 명령 두 곳과 Studio 명령에 같은 번호를 넣으세요.
