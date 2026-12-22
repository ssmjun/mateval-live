# 내 모델의 예상 순위 읽기

**2026년 12월 22일 기준**으로 같은 과제·지표의 공개 점수에 내 결과 1개를 더해 비교합니다. 예를 들어 [강철 항복 강도](matbench.md)의 ExtraTrees 결과는 MAE 78.9599 MPa입니다. 공개 모델 16개 중 2개가 이보다 낮아 **예상 3위 / 17**로 표시됩니다.

| 비교 지표 | 순위가 표시되는 조건 | 공개 점수 수 | 좋은 방향 |
|---|---|---:|---|
| Matbench 회귀 MAE | 과제별 공식 5개 폴드 완료 | 16~20 | 낮을수록 |
| Matbench 분류 ROC AUC | 5개 폴드의 양성 확률로 채점 | 4~8 | 높을수록 |
| Matbench 분류 균형 정확도 | 5개 폴드의 분류 판정으로 채점 | 9~15 | 높을수록 |
| **WBM 고유 원형 F1** | 256,963개 검증 후 고유 원형 215,488개 채점 | 57 | 높을수록 |
| WBM 전체 F1 | 256,963개 검증 완료 | 57 | 높을수록 |
| WBM RMSD AUC | 전체 구조 평가에서 유효한 매칭이 있음 | 57 | 높을수록 |

## 공식 F1 표와 비교하기

[Matbench Discovery의 F1 내림차순 표](https://matbench-discovery.materialsproject.org/?sort=-F1)에서 **Discovery → Unique Prototypes → Require forces**가 기본 조건입니다. 기준일에 공식 표에 표시된 57개 F1 점수를 순서대로 모두 대조했습니다. 공개 모델 66개 중 에너지만 예측하는 9개는 제외합니다.

예를 들어 공개 CHGNet은 **F1 0.611로 57개 중 56번째**입니다. 같은 점수를 새로 제출한다고 가정하면 대시보드에는 **예상 공동 56위 / 58**이 뜹니다. 표의 행 번호는 동점에도 순서대로 붙지만, 대시보드에서는 [공식 모델별 순위 계산][rank]과 같이 동점을 공동 순위로 처리합니다.

## 등수가 달라지는 이유

- **동점**은 같은 순위입니다. 내 점수보다 좋은 값의 수에 1을 더합니다. 공개 자료에 맞춰 Matbench는 소수점 4자리, WBM F1은 3자리, RMSD AUC는 4자리로 반올림해 비교합니다.
- **Matbench**는 폴드별 점수의 평균을 사용합니다. 과거에 분류 결과만 제출한 모델은 균형 정확도에 포함하고, 확률이 필요한 ROC AUC에서는 제외합니다.
- **[WBM](wbm.md)**은 전체를 실행해야 순위가 나옵니다. 공식 Discovery 화면의 기본 지표는 고유 원형 F1입니다. 이 집합은 MP와 겹치는 구조 원형을 제외하고 WBM의 중복 원형마다 한 구조를 남깁니다. 원소 조합이나 단순 물질 수만으로 선별하지 않습니다.
- **비교 대상**은 힘을 예측하고 해당 지표를 공개한 활성 모델입니다. 전체 F1과 RMSD AUC도 같은 필터를 사용합니다. 공식 화면에서 필터 또는 평가 집합을 바꾸면 등수가 달라질 수 있습니다.

예제·부분 실행, 검증에 실패한 기록, 정의되지 않은 지표는 순위를 비웁니다. 각 지표는 독립적입니다. **공식 종합 순위나 제출 자격은 산출하지 않으며, 모델과 결과는 외부로 보내지 않습니다.** 학습 데이터 중복과 사전학습 조건은 별도로 확인하세요.

## 검증과 재현

| 자료 | 검증 내용 |
|---|---|
| [Matbench 과제별 공개표][mb] | [기본 모델의 13개 과제](matbench.md#검산-범위와-한계)에서 공식 점수 함수와 65개 폴드 × 4개 지표가 일치했습니다. |
| [Discovery 모델 카드][mbd] · [공식 채점 함수][score] | [CHGNet 0.3.0][chg]의 공개 예측값 256,963개를 재채점해 두 평가 집합의 지표·건수 26개가 공식 함수와 일치했습니다. 전체 F1은 0.610, 고유 원형 F1은 0.611입니다. 이 검증에는 기존 예측값을 사용했습니다. |

실행 폴더의 `scores.json`에서 `comparison`을 열면 기준일, 출처, 커밋, 비교 대상 수, 동점 수를 확인할 수 있습니다. 순위는 저장소에 포함된 [Matbench 점수표](../matfm_live/data/matbench_ranks.json)와 [Discovery 점수표](../matfm_live/data/discovery_ranks.json)를 읽어 계산합니다. 공식 사이트가 바뀌어도 저장된 결과는 자동으로 갱신되지 않습니다.

[Matbench 자료 생성](../scripts/build_matbench_ranks.py) · [Discovery 자료 생성](../scripts/build_discovery_ranks.py) · [비교 코드](../matfm_live/ranking.py) · [공식 동점 규칙][rank]

[mb]: https://github.com/materialsproject/matbench/tree/b43343d055caacb1c01d0ee30baf1850d09ccdca/docs_src/Leaderboards%20Per-Task
[mbd]: https://github.com/janosh/matbench-discovery/tree/d7c6d09395f2267aaf447d645d45e7b22e1b6508/matbench_discovery/models
[score]: https://github.com/janosh/matbench-discovery/blob/d7c6d09395f2267aaf447d645d45e7b22e1b6508/matbench_discovery/metrics/discovery.py
[chg]: https://github.com/janosh/matbench-discovery/blob/d7c6d09395f2267aaf447d645d45e7b22e1b6508/matbench_discovery/models/chgnet/chgnet-0.3.0.yml
[rank]: https://github.com/janosh/matbench-discovery/blob/d7c6d09395f2267aaf447d645d45e7b22e1b6508/site/src/lib/rankings.ts
