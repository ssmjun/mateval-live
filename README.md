# MatEval Live

[Read the English version →](https://github.com/ssmjun/mateval-live/tree/english)

Matbench와 Matbench Discovery에서 소재 모델을 평가하고 예측값과 오차를 실시간으로 확인하세요.

**[Live Demo ↗](https://ssmjun.github.io/mateval-live/)** · [HTML 데모 내려받기 (ZIP)](https://github.com/ssmjun/mateval-live/raw/refs/heads/main/docs/media/MatEval-Live-Preview.zip)

![산화물 6개의 구조 최적화 과정에서 원자 위치와 에너지가 변해요. 마지막에는 DFT로 계산한 원자 위치가 청록색 고리로 보여요.](docs/media/wbm-relaxation-2787ee8f2f.webp)

CHGNet이 산화물 6개의 구조를 최적화한 기록을 모았어요. 마지막에 보이는 청록색 고리는 DFT로 계산한 원자 위치예요.

## 시작하기

Studio의 **실험 실행**에서 모델과 체크포인트, 벤치마크를 선택하세요. **평가 시작**을 누르면 **평가 결과**가 실시간으로 갱신돼요.

- **Matbench**에서는 각 평가 구간(폴드)이 끝날 때마다 점수와 시료별 예측 오차를 볼 수 있어요.
- **Matbench Discovery**의 WBM 예제에서는 구조 최적화 중 원자의 움직임을 3D로 보고 에너지와 최대 힘의 변화를 확인해요.

**49초 사용법 영상**에서는 Matbench Discovery의 WBM 산화물 96개 중 모델과 DFT의 안정성 판정이 다른 4개를 찾아요. Yb₂CrSbO₆를 열어 모델의 판정이 바뀐 71회차를 살펴보고 최종 원자 위치를 비교해 보세요.

![Matbench Discovery에서 WBM만 선택하고 판정 불일치 4개를 찾은 뒤 Yb₂CrSbO₆의 최적화 과정을 재생하고 모델과 DFT의 최종 구조를 겹쳐 보는 과정](docs/media/tutorial-mae-9584e36e66.webp)

웹에서 **Live Demo**를 열거나, ZIP 파일을 풀고 `MatEval-Live-Preview.html`을 여세요. **Matbench Discovery**만 켜고 **물질 수**가 96개인지 확인하세요. **예제 결과 열기**를 누르면 영상과 같은 저장된 결과가 보여요.

데모와 첫 실험에서는 머신러닝 기반 원자 간 퍼텐셜(MLIP)의 예로 **CHGNet 0.3.0**을 사용해요. Studio에서는 다른 MLIP나 직접 학습한 모델의 체크포인트로도 평가할 수 있어요. 두 화면 모두 오른쪽 위 **English** 버튼으로 언어를 바꿀 수 있어요.

### Studio 열기

<details>
<summary><strong>처음 설치하고 열기</strong> (Linux, Conda, NVIDIA GPU)</summary>

GPU를 할당받은 터미널에서 실행하세요. 이미 저장소를 복제했다면 저장소 폴더에서 `conda create`부터 시작하세요.

```bash
git clone https://github.com/ssmjun/mateval-live.git
cd mateval-live
conda create -n mateval-live python=3.12 pip
conda activate mateval-live
nvidia-smi
```

`nvidia-smi`의 `CUDA Version`은 드라이버가 지원하는 최대 버전이에요. PyTorch의 CUDA 버전과 꼭 같을 필요는 없어요.

[PyTorch 설치 도구](https://pytorch.org/get-started/locally/)에서 **Stable → Linux → Pip → Python**을 선택하세요. **Compute Platform**에서 서버의 GPU와 드라이버가 지원하는 **CUDA** 버전을 고른 뒤, 표시된 설치 명령을 같은 터미널에서 실행하세요.

이제 Studio를 설치하고 PyTorch가 GPU를 인식하는지 확인하세요.

```bash
python -m pip install --no-cache-dir -e ".[all]" &&
python -c "import torch; print(torch.__version__, torch.version.cuda, torch.cuda.is_available())"
```

CUDA 버전과 `True`가 나오면 `python start.py`를 실행하세요. 처음에는 CHGNet 0.3.0을 준비한 뒤 브라우저가 열려요.

</details>

<details>
<summary><strong>설치한 Studio 다시 열기</strong></summary>

저장소 폴더에서 실행하세요. PyTorch 버전에 `+cpu`가 붙어 있다면 먼저 [기존 환경에서 CUDA용으로 교체하세요](docs/first-run.md#cpu용-pytorch-교체).

```bash
conda activate mateval-live && python start.py
```

</details>

### WBM 물질 3개로 시작해 보세요

1. **실험 실행 → 모델**에서 **CHGNet 0.3.0**을 고르세요. 장치는 GPU(CUDA)로 고정돼요.
2. **평가 범위**에서 **Matbench Discovery**를 켜세요. **Discovery 과제 선택**은 <strong>WBM만 (기본 2개)</strong>로 두세요.
3. **물질 수**에 3을 입력하세요. 실행 중 **예상 MAE**까지 보려면 기본값인 96개로 두세요.
4. **실행 요약**에서 물질 수를 확인하고 **평가 시작**을 누르세요. 처음에는 WBM 데이터를 내려받아요.

브라우저를 닫아도 Studio는 계속 실행돼요. 평가가 끝나면 Studio를 시작한 터미널에서 `Ctrl+C`로 종료하세요.

## 실시간 예측과 결과 분석

실행 중에는 **평가 결과**에서 남은 시간과 계산 실패, 에너지 이상치를 확인하세요.

WBM에서 유효한 예측이 30개 쌓이면 지금까지의 평균 절대 오차가 **예상 MAE**로 표시돼요. 이 항목을 펼쳐 **목표 MAE**를 입력하고 **적용**을 누르면 몇 가지 경우에 목표를 달성하는지 보여 줘요.

![산화물 96개 평가 예시. 1. 남은 시간을 확인해요. 2. 예상 MAE를 펼쳐 목표값을 입력해요. 3. 평가가 끝나면 결과 분석을 열어요.](docs/media/studio-forecast-results.png)

평가가 끝나면 **평가 결과 → 결과 분석**을 여세요.

### 어느 물질에서 오차가 컸나요?

**취약점 → 먼저 확인할 시료**에서 ID를 누르세요. DFT와 모델의 안정성 판정이 다른 물질부터 보여 줘요.

![1. 시료 wbm-4-26499를 선택해요. 2. 모델은 안정, DFT는 불안정으로 판단했어요. 두 ΔE 값의 차이는 86.94 meV/atom이에요. 3. 모델의 판정이 71회차에 바뀌었어요.](docs/media/studio-weakness.png)

### 새 체크포인트가 더 좋은가요?

Studio에서 체크포인트만 바꿔 다시 평가하세요. **모델 비교 → 비교 기준**에서 **같은 평가 조건의 직전 실행**을 고르고 **새로 틀린 시료**와 **새로 맞힌 시료**를 펼쳐 보세요.

![산화물 3개의 테스트용 예측값을 비교한 예시. 1. 직전 실행을 비교 기준으로 골라요. 2. MAE는 27.4983에서 11.0450으로 줄었지만 F1도 0.6667에서 0으로 떨어졌어요. 3. 새로 틀린 시료는 wbm-1-40871이에요.](docs/media/studio-previous-run.png)

HTML 데모에서는 저장된 예제와 공개 모델의 점수만 비교할 수 있어요.

### 목표를 달성했나요?

**목표 설정**에서 MAE, F1, 힘 수렴률 중 필요한 값만 입력하고 **저장**하세요. 각 입력칸 아래에 **달성** 또는 **미달**이 표시돼요.

![산화물 96개 평가 예시. 1. MAE 30 meV/atom 이하, F1 0.80 이상, 힘 수렴률 90% 이상을 입력해요. 2. 저장을 눌러요. 3. F1만 목표를 달성했어요.](docs/media/studio-goals.png)

## 결과 읽는 법

**물질별 분석 → 판정 불일치**를 선택하면 모델과 DFT의 안정성 판정이 다른 산화물 4개만 보여요.

산화물 96개 예제의 **WBM MAE**는 **32.53 meV/atom**이에요. **취약점**을 열어 보면 **힘 수렴** 85개의 MAE는 29.76, **힘 미수렴** 11개는 53.89로 차이가 나요. 이 점수는 해당 표본에만 적용돼요.

[안정성 판정이 다른 4개 물질의 3D 구조 살펴보기](docs/example.md)

---

<details>
<summary><strong>다른 실험과 실행 환경</strong></summary>

- [첫 실험, GPU 설정과 원격 접속](docs/first-run.md)
- [모델과 체크포인트 바꾸기](docs/checkpoints.md)
- [Discovery 5개 과제 실행하기](docs/discovery-extras.md)
- [Studio에서 비교 기준 고정하기](docs/studio.md#결과-분석)

</details>

<details>
<summary><strong>평가 기준과 계산 방법</strong></summary>

- [Matbench 13개 과제와 채점 기준](docs/reference/matbench.md)
- [WBM 표본과 전체 평가](docs/wbm.md)
- [예상 순위와 공개 모델 비교](docs/reference/ranking.md)
- [MD 시간 계산법](docs/reference/md.md)
- [실행 구조와 기록 형식](docs/reference/design.md)

</details>

<details>
<summary><strong>사용법 영상</strong></summary>

<strong>목표 MAE 설정과 물질별 분석 (29초)</strong>

![목표 MAE를 설정하고 판정이 다른 물질 4개를 골라 모델과 DFT 구조를 비교하는 29초 영상](docs/media/results-mae-c745d638b2.webp)

**영상 내려받기 (1440p MP4)**

- [산화물 6개의 구조 최적화 (6초)](https://github.com/ssmjun/mateval-live/raw/refs/heads/main/docs/media/MatEval-Structures.mp4?v=58fd7f5a19)
- [WBM 산화물 96개의 안정성 판정과 구조 비교 (49초)](https://github.com/ssmjun/mateval-live/raw/refs/heads/main/docs/media/MatEval-Live-Tutorial.mp4?v=bacc6cda76)
- [Discovery 5개 과제 예제 (36초)](https://github.com/ssmjun/mateval-live/raw/refs/heads/main/docs/media/MatEval-Discovery-Extras.mp4?v=828486bd4e)
- [목표 MAE와 물질별 분석 (29초)](https://github.com/ssmjun/mateval-live/raw/refs/heads/main/docs/media/MatEval-Results.mp4?v=f471b892bb)

</details>
