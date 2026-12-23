# MatEval Live

Matbench와 Matbench Discovery에서 내 모델을 평가해 보세요.<br>
공개 모델과 점수를 비교하고, DFT 판정과 모델 예측이 다른 물질의 결정 구조를 3D로 살펴볼 수 있어요.

**[설치 없이 써 보기 (ZIP)](https://github.com/ssmjun/matfm-live/raw/refs/heads/main/docs/media/MatEval-Live-Preview.zip)**

압축을 풀고 `MatEval-Live-Preview.html`을 열면 영상 속 산화물 96개의 결과가 나와요. 평가 결과 상단에서 **Discovery 전체 과제** 또는 **Matbench 시각화**를 고르면 다른 예제로 전환할 수 있어요.

[![산화물 96개의 MAE를 50, 30, 20 meV/atom과 비교하고 DFT와 모델의 판정이 다른 물질을 찾는 29초 영상](docs/media/results-mae-7607b644c2.webp)](docs/example.md)

## 시작하기

<details>
<summary><strong>처음 한 번만 설치하기</strong> (Linux, Conda, CPU)</summary>

설치가 끝나면 **CHGNet 0.3.0**을 준비하고 브라우저에서 Studio를 열어요. 바로 산화물 예제를 시작해 보세요.

이미 저장소를 복제했다면 [설치 단계부터](docs/first-run.md#설치) 진행하세요.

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

설치 후에는 Studio를 열 때마다 `matfm-live` 폴더에서 이 한 줄만 실행하세요.

```bash
conda activate matfm-live && python start.py
```

### 산화물 3개로 시작해 보세요

1. **실험 실행**에서 **Matbench Discovery**를 켜고 **WBM만**을 선택하세요.
2. **WBM 평가 범위**를 **전체**에서 **산화물 예제**로 바꾸세요.
3. 물질 수가 **3개**인지 확인하고 **평가 시작**을 누르세요.

기본 설정인 **WBM만**에서는 Discovery 5개 과제 중 WBM 데이터를 쓰는 2개만 실행해요. 두 과제는 **결정 안정성**과 **구조 최적화**예요.

5개를 모두 실행하려면 **전체 과제**를 선택하고 **평가 시작**을 누르세요. 필요한 데이터는 서버가 자동으로 내려받아요.

[Discovery 5개 과제 실행 방법 (36초)](docs/discovery-extras.md)

[다른 모델 선택하기](docs/checkpoints.md)

## 결과 읽는 법

5개 과제를 모두 실행해도 화면 위의 **WBM MAE**는 DFT와 비교할 수 있는 WBM 물질로만 계산해요.

영상 속 산화물 96개 중 **4개**에서 DFT와 CHGNet의 안정성 판정이 달랐어요.<br>
같은 96개로 공개 모델 57개와 비교한 표본 순위는 **F1 54위, MAE 52위**예요.

**평가 결과 → 판정 불일치**에서 **Yb₂CrSbO₆**를 선택하세요.<br>
DFT 기준은 **불안정**(+19.68 meV/atom)이지만 CHGNet은 **안정**(최종 −67.26 meV/atom)으로 예측했어요. 모델의 예측이 처음 바뀐 시점은 71회차예요.

[예제 리포트 살펴보기 →](docs/example.md)

---

<details>
<summary><strong>실행 환경</strong></summary>

- [GPU 또는 가상환경 설정](docs/first-run.md#다른-환경)
- [연구실 서버에서 계산하고 노트북으로 보기](docs/first-run.md#원격-실행)
- [설치 오류 해결하기](docs/first-run.md#설치-오류)

</details>

<details>
<summary><strong>평가 기준과 결과 관리</strong></summary>

- [Matbench 13개 과제](docs/matbench.md)
- [WBM 표본과 전체 평가](docs/wbm.md)
- [WBM 순위와 공개 모델의 CPS, CMDS](docs/ranking.md#지표별-순위)
- [Discovery 과제별 데이터와 평가 지표](docs/discovery-extras.md)
- [MD 스텝당 계산 시간과 시뮬레이션 시간](docs/md.md)
- [이전 실행 보기, 삭제, 결과 내보내기](docs/first-run.md#저장과-공유)

</details>

<details>
<summary><strong>사용법 영상</strong></summary>

**첫 평가 실행 방법 (49초)**

Discovery 과제 선택부터 산화물 3개의 안정성 판정과 강철 시료 312개의 예측 오차를 읽는 법까지 담았어요. 금속 여부를 분류한 예제도 확인해 보세요.

[![첫 실행부터 과제 선택과 DFT 판정 비교까지](docs/media/tutorial-mae-1246fb0ad8.webp)](docs/first-run.md)

[단계별 설명 보기](docs/first-run.md)

**영상 내려받기 (1440p MP4)**

- [첫 평가 (49초)](https://github.com/ssmjun/matfm-live/raw/refs/heads/main/docs/media/MatEval-Live-Tutorial.mp4?v=2bf2737ecc)
- [Discovery 5개 과제 실행 방법 (36초)](https://github.com/ssmjun/matfm-live/raw/refs/heads/main/docs/media/MatEval-Discovery-Extras.mp4?v=de271fdab6)
- [MAE 목표와 물질별 분석 (29초)](https://github.com/ssmjun/matfm-live/raw/refs/heads/main/docs/media/MatEval-Results.mp4?v=84b85ec384)

</details>
