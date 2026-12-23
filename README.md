# MatEval Live

Matbench와 Matbench Discovery에서 소재 모델을 평가하고 진행 상황을 실시간으로 확인하세요. 체크포인트를 바꾸면 **어떤 물질의 안정성 판정이 달라졌는지** 3D 구조와 함께 비교할 수 있어요.

**[설치 없이 예제 보기 (ZIP)](https://github.com/ssmjun/matfm-live/raw/refs/heads/main/docs/media/MatEval-Live-Preview.zip)** · **[직접 실행하기](#시작하기)** · **[결과 비교하기](docs/studio.md#결과-분석)**

압축을 풀고 `MatEval-Live-Preview.html`을 열어 보세요. 아래 영상처럼 산화물 96개 중 DFT와 모델의 안정성 판정이 다른 **4개**를 찾을 수 있어요.

[![산화물 96개의 MAE를 50, 30, 20 meV/atom과 비교하고 DFT와 모델의 판정이 다른 물질을 찾는 29초 영상](docs/media/results-mae-7607b644c2.webp)](docs/example.md)

## 시작하기

<details>
<summary><strong>처음 한 번만 설치하기</strong> (Linux, Conda, CPU)</summary>

설치 후 CHGNet 0.3.0을 준비하고 Studio가 열려요. 이미 복제했다면 [설치 단계부터](docs/first-run.md#설치) 진행하세요.

```bash
git clone https://github.com/ssmjun/matfm-live.git &&
cd matfm-live &&
conda create -n matfm-live python=3.12 pip &&
conda activate matfm-live &&
python -m pip install --no-cache-dir torch==2.13.0 --index-url https://download.pytorch.org/whl/cpu &&
python -m pip install --no-cache-dir -e ".[all]" &&
python start.py
```

</details>

### Studio 열기

다음부터는 `matfm-live` 폴더에서 실행하세요.

```bash
conda activate matfm-live && python start.py
```

### 산화물 3개로 시작해 보세요

1. **실험 실행**에서 **Matbench Discovery**를 켜고 **WBM만**을 선택하세요.
2. **WBM 평가 범위**를 **전체**(256,963개)에서 **산화물 예제**로 바꾸세요.
3. 빠르게 확인하려면 **3개**, 실시간 오차 예측도 보려면 **96개**로 정하고 **평가 시작**을 누르세요.

[다른 모델 선택하기](docs/checkpoints.md) · [Discovery 5개 과제 실행하기](docs/discovery-extras.md#studio에서-실행하기) · [Matbench로 강철 평가하기](docs/first-run.md#평가-시작)

## 실시간 예측과 결과 분석

실행 중에는 남은 시간과 계산 실패, 에너지 이상치를 확인하세요. WBM에서 유효한 예측이 30개 쌓이면 **예상 MAE**를 펼쳐 보세요. 목표를 입력하면 남은 물질의 오차에 따라 몇 가지 경우에 목표를 달성하는지 보여 줘요.

![산화물 96개 평가 예시. 실행 중에는 예상 MAE를 펼쳐 목표를 입력하고, 완료 후에는 결과 분석에서 취약점을 선택해 힘 수렴 여부에 따른 오차를 비교합니다.](docs/media/studio-forecast-results.png)

평가가 끝나면 **평가 결과 → 결과 분석**을 여세요.

| 궁금한 점 | 선택할 탭 |
|---|---|
| 어떤 물질에서 오차가 컸나요? | **취약점**에서 원소나 힘 수렴 여부로 나눠 보고 시료 ID를 누르세요. |
| 새 체크포인트가 더 좋은가요? | **모델 비교**에서 [비교 기준을 고정](docs/studio.md#결과-분석)하고 판정이 달라진 물질을 확인하세요. |
| 내 기준을 충족했나요? | **목표 설정**에서 MAE, F1, 힘 수렴률 등 필요한 값만 입력하세요. |

내 실행끼리 비교하려면 Studio를 사용하세요. HTML 데모에서는 저장된 예제를 분석하고 같은 범위의 공개 점수와 비교할 수 있어요.

## 결과 읽는 법

산화물 96개 예제의 **평균 절대 오차(MAE)는 32.53 meV/atom**이에요. 힘이 수렴한 85개는 **29.76**, 수렴하지 않은 11개는 **53.89**였어요. 이 점수는 해당 표본에만 적용돼요.

[판정이 달라진 산화물 4개와 3D 구조 살펴보기 →](docs/example.md#평가-결과)

---

<details>
<summary><strong>실행 환경</strong></summary>

- [Studio 사용법과 실행 기록 관리](docs/studio.md)
- [GPU 또는 가상환경 설정](docs/first-run.md#다른-환경)
- [연구실 서버에서 계산하고 노트북으로 보기](docs/first-run.md#원격-실행)
- [설치 오류 해결하기](docs/first-run.md#설치-오류)

</details>

<details>
<summary><strong>평가 기준과 결과 관리</strong></summary>

- [Matbench 13개 과제](docs/reference/matbench.md) · [공식 라이브러리로 재채점](docs/native.md)
- [WBM 표본과 전체 평가](docs/wbm.md)
- [WBM 순위와 공개 모델의 CPS, CMDS](docs/reference/ranking.md#지표별-순위)
- [Discovery 과제별 데이터와 평가 지표](docs/discovery-extras.md)
- [MD 스텝당 계산 시간과 시뮬레이션 시간](docs/reference/md.md)
- [이전 실행 보기, 삭제, 결과 내보내기](docs/first-run.md#저장과-공유)
- [실행 구조와 기록 형식](docs/reference/design.md)

</details>

<details>
<summary><strong>사용법 영상</strong></summary>

**산화물 3개와 강철 시료 312개로 첫 평가하기 (49초)**

[![첫 실행부터 과제 선택과 DFT 판정 비교까지](docs/media/tutorial-mae-1246fb0ad8.webp)](docs/first-run.md)

[단계별 설명 보기](docs/first-run.md)

**영상 내려받기 (1440p MP4)**

- [첫 평가 (49초)](https://github.com/ssmjun/matfm-live/raw/refs/heads/main/docs/media/MatEval-Live-Tutorial.mp4?v=2bf2737ecc)
- [Discovery 5개 과제 실행 방법 (36초)](https://github.com/ssmjun/matfm-live/raw/refs/heads/main/docs/media/MatEval-Discovery-Extras.mp4?v=de271fdab6)
- [MAE 목표와 물질별 분석 (29초)](https://github.com/ssmjun/matfm-live/raw/refs/heads/main/docs/media/MatEval-Results.mp4?v=84b85ec384)

</details>
