# MatFM Live

체크포인트를 선택해 **Matbench와 Matbench Discovery 일부**를 실행하고, 오차가 큰 물질의 예측값과 3D 구조를 확인하세요.

**[첫 실험 따라 하기](docs/first-run.md)**　·　**[예제 결과 보기](docs/example.md)**　·　[내 모델 연결](docs/checkpoints.md)　·　[공개 모델 6종](docs/public-models.md)

[![49초 사용법. CHGNet 선택, 평가 시작, 오판한 물질 찾기, 3D 경로 재생, 리포트 저장](docs/media/walkthrough.webp)](https://github.com/ssmjun/matfm-live/raw/refs/heads/main/docs/media/MatFM-Live-Tutorial.mp4)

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

첫 실행 때 기본 체크포인트를 준비합니다. 다음부터는 프로젝트 폴더에서 `conda activate matfm-live && python start.py`를 실행하세요. 내 가중치는 `checkpoints/chgnet/`에 넣거나 **실험 실행 → 링크로 추가**에서 불러옵니다.

## 결과 찾기

| 확인할 내용 | 대시보드에서 열기 |
|---|---|
| 과제 점수와 폴드별 편차 | **평가 결과** → 과제 이름 |
| 오차가 크거나 잘못 분류한 물질 | **물질별 분석** → 큰 회귀 오차 또는 분류 오판 → 시료 |
| 3D 구조와 수렴 여부 | **물질별 분석** → WBM 시료 → 최대 힘 |
| 초/스텝과 물리 시간 | **평가 결과** → 실행 시간 |
| 공유용 파일 | **내보내기** → 전체 HTML 리포트 또는 CSV |

[Matbench 13개 과제](docs/matbench.md) · [WBM 산화물 96개와 데이터 출처](docs/wbm.md) · [MD 측정](docs/md.md) · [서버에서 실행](docs/first-run.md#원격-실행)

Discovery는 WBM 산화물 표본만 평가합니다. 공식 전체 순위를 산출하지 않습니다.
