# 공식 Matbench 라이브러리로 재채점하기

Matbench v0.1의 개별 과제에서 남긴 JSONL 파일을 공식 Python 라이브러리로 검증하고 `results.json.gz`로 변환할 수 있습니다. 원래 예측을 재사용하므로 모델이나 GPU가 필요하지 않습니다. Matbench Discovery 기록은 별도 형식입니다.

## 선택 설치

공식 라이브러리로 재채점할 때만 필요합니다. Git과 Python 3.12를 준비하고 프로젝트 폴더에서 새 가상환경을 열어 실행하세요.

```bash
python -m pip install -e ".[matbench]"
python -m pip install "matminer==0.10.1" "matbench @ git+https://github.com/materialsproject/matbench.git@b43343d055caacb1c01d0ee30baf1850d09ccdca"
```

[검증에 사용한 Matbench 커밋](https://github.com/materialsproject/matbench/tree/b43343d055caacb1c01d0ee30baf1850d09ccdca)은 버전 문자열을 이전 PyPI 배포판과 공유합니다. PyPI 0.6은 공식 분할 데이터에는 사용할 수 있지만 과거 분류 점수 계산 방식에 차이가 있습니다. 변환기는 라이브러리의 확률 ROC AUC 계산이 맞는지 시작할 때 검사합니다. PyPI 0.6을 이미 설치했다면 별도 가상환경을 사용하세요.

## 실행

MatEval Live의 과제별 실행 기록을 `gap.jsonl`, `metal.jsonl`로 저장한 예입니다. 각 파일은 하나의 과제와 완료된 5개 폴드를 포함해야 합니다.

```bash
python -m matfm_live.native_matbench gap.jsonl metal.jsonl -o results.json.gz
```

기본 데이터 위치는 `MATFM_CACHE` 또는 `~/.cache/matfm_live`입니다. 파일이 없으면 해당 과제의 원본 데이터를 내려받습니다. `MATMINER_DATA`를 지정한 경우 그 경로에 미리 받아 둔 데이터만 사용합니다. 기존 출력 파일은 덮어쓰지 않습니다. 메모리 사용을 줄이기 위해 과제를 순서대로 읽고 해제합니다. 공식 로더는 큰 MP 과제의 모든 구조를 메모리로 읽으므로 충분한 RAM이 필요합니다.

1. 과제명, 단위, 데이터 해시, 폴드 수, 시료 수를 확인합니다.
2. 각 공식 폴드에서 `get_test_data(include_target=True)`가 반환하는 ID 순서와 정답을 로그와 비교합니다. 변경된 값이나 중복이나 누락을 발견하면 변환을 중단합니다.
3. 회귀는 그대로 예측값을, 분류는 양성 확률을 `task.record`에 전달합니다. [공식 분류 규약](https://github.com/materialsproject/matbench/blob/main/docs_src/How%20To%20Use/probability-migration.md)에 따라 ROC AUC는 연속 확률, 균형 정확도는 양성 확률이 0.5를 초과하는 판정으로 계산합니다. 이미 반올림한 판정값을 실수로 변환해도 원래 확률은 복원되지 않습니다.
4. 폴드별 주 지표, 평균 및 모집단 표준편차를 비교하고 분류의 균형 정확도도 확인합니다. 공식 `validate()`를 통과한 뒤 `to_file()`로 저장하고 `from_file()`로 다시 열어 전체 점수를 대조합니다.

이 절차에서 눈으로 확인할 수 있는 것은 기록된 예측과 점수 간의 일치 여부입니다. 사전학습 자료 중복, 검증 정책, 학습 과정의 누수, 알고리즘 공개 요건은 별도로 확인해야 합니다. 외부로 전송하거나 공식 순위표에 등록하지 않습니다.

## 독립 확인

```python
from matbench.bench import MatbenchBenchmark

benchmark = MatbenchBenchmark.from_file("results.json.gz")
assert not benchmark.validate()
for task in benchmark.tasks:
    print(task.dataset_name, task.scores)
```
