# MatEval Live에서 Matbench v0.1 평가하기

조성이나 결정 구조로 물성을 예측하는 **회귀 10개, 분류 3개 과제**가 있어요. 결정 안정성과 구조 최적화는 [Matbench Discovery](../wbm.md)에서 평가하세요.

## 실행과 리포트

1. Studio의 **실험 실행 → 평가 범위**에서 **Matbench**를 켜세요.
2. 과제 목록을 펼쳐 **강철 항복 강도**를 고르고 **평가 시작**을 누르세요. [첫 실험 설정](../first-run.md#평가-시작)
3. **평가 결과**에서 과제 이름을 누르면 공식 5개 폴드의 점수와 시료별 예측이 열려요.

[체크포인트 비교](../studio.md#결과-분석) · [내 모델 연결](#우리-모델-연결) · [공식 라이브러리로 재채점](../native.md)

<details>
<summary>터미널에서 실행하고 CSV와 HTML 저장하기</summary>

프로젝트 루트에서 Python 3.12로 실행합니다. 먼저 실험 밴드갭과 금속 분류를 확인하고, 전체 평가가 필요하면 세 번째 명령을 사용하세요. 출력 폴더는 새 경로를 지정합니다.

```bash
python -m pip install -e ".[matbench]"
python -m matfm_live run --model baseline --task matbench_expt_gap,matbench_expt_is_metal
python -m matfm_live run --model baseline --task all --out runs/mb13
```

- 브라우저에서 과제별 진행 상태와 완료된 폴드의 결과를 확인합니다. 백그라운드 배치 실행에는 `--headless`를 붙이세요.
- `report.html`에서 과제를 선택해 개별 예측까지 살펴봅니다. `scores.csv`의 `fold=mean`은 과제별 평균과 표준편차이고 `fold=1`부터 `5`는 개별 폴드의 결과입니다. `scores.json`에는 평가 상태와 지표가 담깁니다.
- 비교할 때는 같은 과제, 같은 지표의 `complete` 행을 사용합니다. 진행 중이거나 건너뛴 과제, 실패한 실행, 검증을 통과하지 못한 기록의 빈 점수는 0으로 대체하지 않습니다.

</details>

## 시료별 예측 살펴보기

전체 폴드 또는 한 폴드를 선택하세요. 구간을 누르면 아래 시료 표만 바뀌어요. 화학식이나 ID로 검색할 수도 있어요.

| 확인할 내용 | 누를 곳 |
|---|---|
| [강철 항복 강도 예측이 얼마나 빗나갔나요?](../example.md#강철-항복-강도) | **예측 오차 분포**에서 막대를 누르세요. 0 왼쪽은 과소 예측, 오른쪽은 과대 예측이에요. |
| [비금속을 금속으로 잘못 분류했나요?](../example.md#금속-여부-분류) | **기준 분류와 모델 예측**에서 비금속 행과 금속 열이 만나는 칸을 누르세요. |

회귀 오차는 예측값에서 기준값을 뺀 값이에요. 산점도의 대각선 위쪽이 과대 예측이에요. 분류는 양성 확률이 0.5를 초과할 때만 양성으로 판정해요.

## 과제별 입력과 평가 기준

조성 과제 4개는 실험 자료를, 결정 구조 과제 9개는 계산 자료를 기준으로 채점합니다. DFT는 밀도 범함수 이론, DFPT는 밀도 범함수 섭동 이론입니다. 아래의 입력은 데이터셋이 제공하는 정보입니다. 모델에 따라 이 중 일부만 사용할 수 있습니다.

<details>
<summary>13개 과제의 입력·단위·기준 자료</summary>

| 과제 | 입력 | 예측 대상 | 기준 자료 | 단위 또는 분류값 |
|---|---|---|---|---|
| `matbench_steels` | 조성 | 강철 항복 강도 | 실험, Citrine | MPa |
| `matbench_expt_gap` | 조성 | 밴드갭 | 실험, Zhuo 외 | eV |
| `matbench_expt_is_metal` | 조성 | 금속 여부 | 실험, Zhuo 외 | 1 금속, 0 비금속 |
| `matbench_glass` | 조성 | 합금의 완전 비정질 형성 여부 | 실험, Landolt–Börnstein | 1 완전 비정질, 0 완전 비정질 아님 |
| `matbench_mp_gap` | 결정 구조 | PBE 밴드갭 | DFT, Materials Project | eV |
| `matbench_mp_is_metal` | 결정 구조 | 금속 여부 | DFT, Materials Project | 1 금속, 0 비금속 |
| `matbench_mp_e_form` | 결정 구조 | 원자당 형성 에너지 | DFT, Materials Project | eV/atom |
| `matbench_perovskites` | 결정 구조 | 페로브스카이트 5원자 단위 셀당 형성 에너지 | DFT, Castelli 외 | eV/unit cell |
| `matbench_jdft2d` | 결정 구조 | 2D 소재 박리 에너지 | DFT, JARVIS | meV/atom |
| `matbench_log_gvrh` | 결정 구조 | VRH 평균 전단 탄성률의 상용로그 | DFT, Materials Project | log₁₀(GPa) |
| `matbench_log_kvrh` | 결정 구조 | VRH 평균 체적 탄성률의 상용로그 | DFT, Materials Project | log₁₀(GPa) |
| `matbench_dielectric` | 결정 구조 | 굴절률 n | DFPT, Materials Project | 무차원 |
| `matbench_phonons` | 결정 구조 | 포논 상태밀도에서 주파수가 가장 높은 피크의 위치 | DFPT, Petretto 외 | cm⁻¹ |

탄성률은 Voigt–Reuss–Hill(VRH) 평균을 GPa로 표현한 뒤 상용로그를 취합니다. 따라서 두 탄성률 과제의 MAE는 로그 척도에서의 오차입니다.

세부 정의는 [Matbench 공식 과제 목록](https://github.com/materialsproject/matbench/blob/main/matbench/matbench_v0.1_dataset_metadata.json), [matminer 데이터셋 설명](https://hackingmaterials.lbl.gov/matminer/dataset_summary.html#matbench-dielectric), [Materials Project의 굴절률 계산법](https://github.com/materialsproject/public-docs/blob/main/methodology/dielectricity.md)을 참고하세요.

</details>

## ExtraTrees 평가 결과

13개 과제의 65개 폴드에서 **테스트 예측 408,062건**을 기록했습니다. 같은 물질이 여러 과제에 등장하면 과제마다 한 건씩 집계합니다.

<details>
<summary>ExtraTrees 학습 환경과 5개 폴드 평균 계산법</summary>

이 실험에는 scikit-learn 1.8.0의 ExtraTrees를 사용했습니다. 폴드마다 트리 64개, 난수 시드 42로 새로 학습했습니다. 원소별 원자 비율만 사용하므로 조성이 같고 원자 배치가 다른 두 구조를 구별할 수 없습니다. 실험 환경은 Python 3.12, NumPy 2.3.5, pymatgen 2025.10.7입니다. 대형 과제에서는 구조에서 조성을 미리 추출하고 학습에 최대 두 스레드를 사용했습니다.

화면의 폴드 1~5는 공식 `fold_0`~`fold_4`에 대응합니다. 계산에는 반올림 전 예측값을 사용했습니다. 평균은 다섯 폴드 점수에 같은 가중치를 주며, ± 값은 폴드 간 모집단 표준편차(`ddof=0`)입니다. 표에는 소수점 다섯 자리까지 표시했습니다.

</details>

### 회귀 10개 과제

평균 절대 오차(MAE)는 **낮을수록** 좋아요. 단위가 다른 과제의 MAE를 직접 비교하지 마세요.

<details>
<summary>과제별 MAE와 폴드별 결과</summary>

| 과제 | 시료 수 | MAE 평균 ± 표준편차 ↓ | 폴드 1 | 폴드 2 | 폴드 3 | 폴드 4 | 폴드 5 |
|---|---:|---:|---:|---:|---:|---:|---:|
| `matbench_dielectric` (무차원) | 4,764 | **0.43679** ± 0.07409 | 0.34812 | 0.35913 | 0.53861 | 0.44556 | 0.49252 |
| `matbench_expt_gap` (eV) | 4,604 | **0.46195** ± 0.01739 | 0.44879 | 0.45625 | 0.49368 | 0.46592 | 0.44512 |
| `matbench_jdft2d` (meV/atom) | 636 | **53.45448** ± 12.89741 | 41.10582 | 60.22845 | 73.65306 | 38.44746 | 53.83762 |
| `matbench_log_gvrh` (log₁₀(GPa)) | 10,987 | **0.12520** ± 0.00194 | 0.12436 | 0.12329 | 0.12527 | 0.12420 | 0.12888 |
| `matbench_log_kvrh` (log₁₀(GPa)) | 10,987 | **0.10163** ± 0.00334 | 0.09785 | 0.09947 | 0.09952 | 0.10572 | 0.10557 |
| `matbench_mp_e_form` (eV/atom) | 132,752 | **0.13764** ± 0.00182 | 0.13707 | 0.13648 | 0.14100 | 0.13577 | 0.13788 |
| `matbench_mp_gap` (eV) | 106,113 | **0.32139** ± 0.00259 | 0.32071 | 0.31872 | 0.31884 | 0.32333 | 0.32535 |
| `matbench_perovskites` (eV/unit cell) | 18,928 | **0.70094** ± 0.01239 | 0.70732 | 0.71947 | 0.69676 | 0.69925 | 0.68189 |
| `matbench_phonons` (cm⁻¹) | 1,265 | **62.24809** ± 3.33514 | 68.33916 | 61.36167 | 62.75920 | 60.14284 | 58.63759 |
| `matbench_steels` (MPa) | 312 | **78.95991** ± 8.32003 | 91.50392 | 68.14196 | 77.29579 | 84.80103 | 73.05685 |

</details>

### 분류 3개 과제

금속 여부와 완전 비정질 형성 여부를 예측해요. ROC AUC와 균형 정확도 모두 **높을수록** 좋아요.

<details>
<summary>양성 판정 기준과 두 지표의 차이</summary>

두 금속 과제는 금속이 양성이에요. `matbench_expt_is_metal`은 실험, `matbench_mp_is_metal`은 DFT가 기준이에요. `matbench_glass`는 완전 비정질일 때만 양성이에요.

- **ROC AUC**는 기준 분류가 1인 시료에 0인 시료보다 더 높은 확률을 부여하는지 평가합니다. 확률이 같으면 0.5점으로 계산합니다. 각 폴드에서 구한 AUC 5개의 평균을 보고합니다.
- **균형 정확도**는 두 클래스의 재현율을 평균합니다. 예측 확률이 **0.5를 초과하면 1**, 정확히 0.5이거나 그보다 낮으면 0으로 판정합니다.

</details>

<details>
<summary>과제별 ROC AUC와 균형 정확도</summary>

| 과제 | 시료 수 | ROC AUC 평균 ± 표준편차 ↑ | 폴드 1 | 폴드 2 | 폴드 3 | 폴드 4 | 폴드 5 |
|---|---:|---:|---:|---:|---:|---:|---:|
| `matbench_expt_is_metal` | 4,921 | **0.95218** ± 0.00375 | 0.95317 | 0.95811 | 0.94931 | 0.94717 | 0.95313 |
| `matbench_glass` | 5,680 | **0.94128** ± 0.00756 | 0.95146 | 0.94435 | 0.92832 | 0.94270 | 0.93959 |
| `matbench_mp_is_metal` | 106,113 | **0.94039** ± 0.00065 | 0.94110 | 0.94011 | 0.94046 | 0.94097 | 0.93930 |

| 과제 | 시료 수 | 균형 정확도 평균 ± 표준편차 ↑ | 폴드 1 | 폴드 2 | 폴드 3 | 폴드 4 | 폴드 5 |
|---|---:|---:|---:|---:|---:|---:|---:|
| `matbench_expt_is_metal` | 4,921 | **0.88656** ± 0.00474 | 0.88724 | 0.89422 | 0.88103 | 0.88210 | 0.88823 |
| `matbench_glass` | 5,680 | **0.84218** ± 0.01536 | 0.86180 | 0.83410 | 0.81699 | 0.84998 | 0.84806 |
| `matbench_mp_is_metal` | 106,113 | **0.88507** ± 0.00099 | 0.88643 | 0.88435 | 0.88441 | 0.88610 | 0.88406 |

</details>

## 우리 모델 연결

`my_model.py`에 과제 이름을 받는 `make_model(task)`를 정의합니다. 아래 예시는 기본 모델을 호출하므로 마지막 줄을 해당 과제에 맞는 모델 생성 코드로 교체하세요. 폴드마다 전처리기와 학습기가 새로 만들어져야 합니다.

```python
from matfm_live.matbench_runner import CLASSIFICATION, baseline

def make_model(task):
    return baseline(classification=task in CLASSIFICATION)
```

```bash
python -m matfm_live run --model my_model --suite matbench --task all
```

- `make_model(task)`가 있으면 우선 호출합니다. 없으면 회귀에는 `make_regressor()`, 분류에는 `make_classifier()`를 사용합니다. 여러 과제 중 지원하지 않는 유형은 건너뛴 상태로 기록합니다.
- `fit(X, y)`에는 해당 폴드의 훈련 데이터만 전달합니다. 검증 세트 구성, 조기 종료, 하이퍼파라미터 선택은 이 범위에서 마칩니다. 테스트 입력에는 기준값과 분류 결과가 포함되지 않습니다.
- `X`는 과제에 따라 화학식 문자열 또는 pymatgen `Structure`의 시퀀스입니다. 시료가 5만 개 이상인 구조 과제에서 사용자 모델은 임시 디스크에서 필요한 구조를 읽습니다. 인덱싱, 슬라이싱, 반복을 지원하며, 메모리가 부족하면 `list(X)`로 전체를 한 번에 읽지 마세요. 임시 디스크 공간도 확보해야 합니다.
- 회귀의 `predict(X)`는 입력 순서대로 유한한 수치 벡터를 반환합니다. 분류의 `predict_proba(X)`는 행마다 합이 1인 두 열의 실수 확률을 반환합니다. 열 순서는 `classes_`에서 읽고 생략하면 0, 1 순서를 사용합니다.
- 에너지와 힘만 출력하는 MLIP를 사용한다면 대상 물성에 맞는 예측기가 별도로 필요합니다. 사전학습 자료와 테스트 시료의 중복 여부도 기록하세요.

## 검산 범위와 한계

ExtraTrees 예제의 65개 폴드에서 지표 4개씩 **총 260개 값**이 공식 채점 함수와 허용오차 안에서 일치했어요. 로컬 검산 결과이며 공식 리더보드에 제출하지 않았어요.

<details>
<summary>분할·원자료 검증, 지표별 허용오차와 한계</summary>

1. [Matbench 공식 코드](https://github.com/materialsproject/matbench)와 [원 논문](https://doi.org/10.1038/s41524-020-00406-3)을 따릅니다. [PyPI 0.6 배포본](https://pypi.org/project/matbench/0.6/#files)에서 공식 분할 JSON을 읽고 [matminer 메타데이터](https://github.com/hackingmaterials/matminer/blob/main/src/matminer/datasets/dataset_metadata.json)에 명시된 과제별 데이터를 Materials Project 서버에서 받습니다. 분할 배포본과 과제별 데이터 파일의 SHA-256을 확인합니다.
2. 과제마다 훈련 및 테스트 분할의 중복과 누락을 검사하고 각 ID가 테스트에 한 번씩 등장하는지 확인합니다. 보고서를 만들 때 각 폴드의 시료 ID와 기준값을 공식 데이터와 대조하고, 저장한 예측으로 점수를 다시 계산합니다.
3. 위 실험은 [공식 Matbench의 `score_array`](https://github.com/materialsproject/matbench/blob/b43343d055caacb1c01d0ee30baf1850d09ccdca/matbench/data_ops.py)와 **65개 폴드 × 4개 지표, 총 260개 값이 모두 일치**했습니다. 상대 허용오차는 `1e-10`, 절대 허용오차는 `1e-12`입니다. 회귀는 MAE, RMSE, MAPE, 최대 절대 오차, 분류는 ROC AUC, 균형 정확도, 정확도, F1을 대조했습니다. MAPE는 기준값의 절댓값이 `1e-5`를 초과하는 시료에 대해 비율로 계산합니다.
4. 이 검증은 해당 실행에서 기록한 예측의 채점이 공식 함수와 일치함을 확인합니다. 사전학습 데이터 중복이나 사용자 모델 내부의 정보 누수까지 판별할 수는 없습니다. 공식 라이브러리로 제출 형식 파일을 생성하는 절차는 [재채점 안내](../native.md)에 있습니다.

</details>

기본 데이터 캐시는 `~/.cache/matfm_live`이며 `MATFM_CACHE`로 변경할 수 있습니다. 원본 데이터와 분할 파일을 한 번 내려받으면 같은 과제에 다시 사용할 수 있습니다. 시료별 기준값이 포함된 HTML과 로그를 공개하기 전에는 원천별 데이터 이용 조건을 확인하세요.
