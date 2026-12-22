# MatFM Live

Matbench와 Matbench Discovery에서 내 모델을 평가해 보세요.<br>
공개 모델과 점수를 비교하고, 예측이 빗나간 물질의 결정 구조를 3D로 살펴볼 수 있어요.

**[설치 없이 써 보기 (ZIP)](https://github.com/ssmjun/matfm-live/raw/refs/heads/main/docs/media/MatFM-Live-Preview.zip)**

압축을 풀고 `MatFM-Live-Preview.html`을 열면 영상 속 산화물 96개의 결과가 나와요.

[![산화물 96개의 MAE를 50, 30, 20 meV/atom과 비교하고 오판한 물질을 찾는 29초 영상](docs/media/results-mae-3b60ac01ac.webp)](docs/example.md)

## 시작하기

처음 실행하면 **CHGNet 0.3.0**이 준비되고 브라우저가 열려요.

<details>
<summary><strong>처음 설치하기</strong> (Linux, Conda, CPU)</summary>

```bash
git clone https://github.com/ssmjun/matfm-live.git &&
cd matfm-live &&
conda create -n matfm-live python=3.12 pip &&
conda activate matfm-live &&
python -m pip install --no-cache-dir torch==2.13.0 --index-url https://download.pytorch.org/whl/cpu &&
python -m pip install --no-cache-dir -e ".[all]" &&
python start.py
```

이미 저장소를 복제했다면 [설치 단계부터](docs/first-run.md#설치) 진행하세요.

</details>

<details>
<summary><strong>다시 실행하기</strong></summary>

`matfm-live` 폴더에서 실행하세요.

```bash
conda activate matfm-live && python start.py
```

</details>

### 산화물 3개로 시작해 보세요

1. **실험 실행**에서 **Matbench Discovery**만 선택하세요.
2. **WBM 평가 범위**를 **전체**에서 **산화물 예제**로 바꾸세요.
3. 물질 수가 **3개**인지 확인하고 **평가 시작**을 누르세요.

CHGNet 가중치나 원소 임베딩이 있다면 [파일이나 공개 링크로 추가하세요](docs/checkpoints.md).

## 결과 읽는 법

영상 속 CHGNet은 산화물 96개 중 **4개**의 안정성을 잘못 예측했어요.<br>
같은 96개로 공개 모델 57개와 비교한 표본 순위는 **F1 54위, MAE 52위**예요.

**평가 결과 → 틀린 물질**에서 **Yb₂CrSbO₆**를 선택하세요.<br>
71번째 평가에서 예측이 ‘안정’으로 바뀌었어요. DFT 기준으로는 ‘불안정’인 물질이에요.

[예제 리포트 살펴보기 →](docs/example.md)

---

<details>
<summary><strong>모델과 실행 환경</strong></summary>

- [GPU 또는 가상환경 설정](docs/first-run.md#다른-환경)
- [연구실 서버에서 계산하고 노트북으로 보기](docs/first-run.md#원격-실행)
- [설치 오류 해결하기](docs/first-run.md#설치-오류)
- [내 체크포인트 연결하기](docs/checkpoints.md)
- [공개 모델 6종 비교하기](docs/public-models.md)

</details>

<details>
<summary><strong>평가 기준과 결과 관리</strong></summary>

- [Matbench 13개 과제](docs/matbench.md)
- [WBM 표본과 전체 평가](docs/wbm.md)
- [WBM 순위와 공개 모델의 CPS, CMDS](docs/ranking.md#지표별-순위)
- [MD 스텝당 계산 시간과 시뮬레이션 시간](docs/md.md)
- [이전 실행 보기, 삭제, 결과 내보내기](docs/first-run.md#저장과-공유)

</details>

<details>
<summary><strong>영상으로 따라 하기</strong></summary>

**첫 평가 따라 하기 (49초)**

강철 시료 312개와 산화물 3개를 함께 평가하는 과정을 담았어요.

[![첫 실행부터 과제 선택과 오판 분석까지](docs/media/tutorial-mae-1760524aeb.webp)](docs/first-run.md)

[단계별 설명 보기](docs/first-run.md)

**영상 내려받기 (1440p MP4)**

- [첫 평가 (49초)](https://github.com/ssmjun/matfm-live/raw/refs/heads/main/docs/media/MatFM-Live-Tutorial.mp4?v=72e6bc8f35)
- [MAE 목표와 물질별 분석 (29초)](https://github.com/ssmjun/matfm-live/raw/refs/heads/main/docs/media/MatFM-Results.mp4?v=53147cdac7)

</details>
