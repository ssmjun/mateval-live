# MatFM Live

체크포인트를 끌어 놓고 **Matbench**와 **Matbench Discovery** 중 원하는 평가를 실행하세요. 실시간으로 과제별 점수와 예상 순위를 보고, 틀린 물질의 3D 구조를 확인할 수 있습니다.

**[첫 실험 따라 하기](docs/first-run.md)**　·　**[예제 결과 보기](docs/example.md)**　·　[내 모델 연결](docs/checkpoints.md)　·　[공개 모델 6종](docs/public-models.md)

[![49초 사용법. WBM 범위 선택, 강철 312개와 산화물 3개 평가, 예상 순위와 틀린 물질 확인](docs/media/walkthrough.webp)](https://github.com/ssmjun/matfm-live/raw/refs/heads/main/docs/media/MatFM-Live-Tutorial.mp4)

[사용 영상 내려받기 · MP4 · 1080p · 49초](https://github.com/ssmjun/matfm-live/raw/refs/heads/main/docs/media/MatFM-Live-Tutorial.mp4)

## 시작하기

Linux에서 Conda로 CPU 예제를 실행합니다. [이미 복제한 경우](docs/first-run.md#설치) · [venv 또는 GPU](docs/first-run.md#다른-환경) · [설치 오류](docs/first-run.md#설치-오류)

```bash
git clone https://github.com/ssmjun/matfm-live.git &&
cd matfm-live &&
conda create -n matfm-live python=3.12 pip &&
conda activate matfm-live &&
python -m pip install --no-cache-dir torch==2.13.0 --index-url https://download.pytorch.org/whl/cpu &&
python -m pip install --no-cache-dir -e ".[all]" &&
python start.py
```

**영상처럼 짧게 실행하려면** CHGNet 0.3.0에서 **WBM 평가 범위 → 예제 · 산화물**을 선택한 뒤 **Matbench → 강철 항복 강도**를 함께 체크하세요. 기본값인 **전체**는 256,963개를 계산합니다. 일부만 무작위로 뽑으려면 **일부 · 직접 지정**을 선택하세요.

다음부터는 프로젝트 폴더에서 `conda activate matfm-live && python start.py`로 실행합니다.

## 결과 찾기

| 확인할 내용 | 대시보드에서 열기 |
|---|---|
| 지난 결과 다시 보기·삭제 | **실험 실행** → 이전 실행 보기 |
| 과제 점수와 [기준일별 예상 순위](docs/ranking.md) | **평가 결과** → 과제 이름 |
| WBM에서 같은 물질로 비교한 순위 | **평가 결과** → 순위표 보기 |
| 모델이 놓친 안정 물질 | **물질별 분석** → 안정한데 불안정으로 예측 |
| 오차가 크거나 잘못 분류한 물질 | **물질별 분석** → 큰 회귀 오차 또는 분류 오판 → 시료 |
| 3D 구조와 수렴 여부 | **물질별 분석** → WBM 시료 → 최대 힘 |
| 초/스텝과 물리 시간 | **평가 결과** → 실행 시간 |
| 공유용 파일 | **내보내기** → 전체 HTML 리포트 또는 CSV |

[Matbench 13개 과제](docs/matbench.md) · [WBM 표본·전체와 채점 기준](docs/wbm.md) · [MD 측정](docs/md.md) · [서버에서 실행](docs/first-run.md#원격-실행)

**Discovery**는 [결정 안정성·구조 최적화](docs/wbm.md#어떤-과제를-실행하나)를 평가합니다. 표본 순위는 같은 물질에서 공개 모델 57개의 예측을 다시 채점한 참고값입니다. 기준일은 2026년 12월 22일입니다. WBM 전체 실행에서는 [공식 표](https://matbench-discovery.materialsproject.org/?sort=-F1)와 같은 고유 원형 F1과 힘 예측 모델 필터를 사용합니다. 공식 리더보드에 결과를 제출하지 않습니다.
