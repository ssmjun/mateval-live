# 내 모델의 예상 순위 읽기

같은 과제와 지표로 평가한 **2026년 12월 22일 기준** 공개 점수에 내 결과를 더해 순위를 계산합니다.

예를 들어 [강철 항복 강도](matbench.md)의 ExtraTrees 결과는 MAE 78.9599 MPa입니다. 공개 모델 16개 중 2개가 이보다 낮아 **예상 3위 / 17**로 표시됩니다.

| 비교 지표 | 순위가 표시되는 조건 | 공개 점수 수 | 좋은 방향 |
|---|---|---:|---|
| Matbench 회귀 MAE | 과제별 공식 5개 폴드 완료 | 16~20 | 낮을수록 |
| Matbench 분류 ROC AUC | 5개 폴드의 금속 또는 완전 비정질 형성 확률로 채점 | 4~8 | 높을수록 |
| Matbench 분류 균형 정확도 | 5개 폴드의 분류 판정으로 채점 | 9~15 | 높을수록 |
| WBM 산화물 예제와 표본 F1 | 같은 물질을 다시 채점한 참고 순위 | 57 | 높을수록 |
| **WBM 고유 원형 F1** | 256,963개 검증 후 고유 원형 215,488개 채점 | 57 | 높을수록 |
| WBM 전체 F1 | 256,963개 검증 완료 | 57 | 높을수록 |
| WBM RMSD AUC | 전체 구조 평가에서 유효한 매칭이 있음 | 57 | 높을수록 |

## 지표별 순위

**평가 결과**에서 지표를 누르면 해당 순위표가 열립니다. 열 제목을 누르면 좋은 점수부터 정렬하고, 다시 누르면 표시 순서가 뒤집힙니다.

동점은 공동 순위입니다. 점수가 없는 모델은 해당 지표에서만 제외합니다.

| 화면 | 비교하는 값 | 내 결과 |
|---|---|---|
| **WBM** | 안정성 F1, 에너지 MAE, 정밀도, 재현율, 정확도 | 같은 물질을 평가한 57개 공개 모델과 비교 |
| **종합 (CPS)** | 고유 원형 F1, 구조 일치도, 열전도도 | 전체 WBM과 포논 결과가 필요해 공개 모델 57개만 표시 |
| **MD (CMDS)** | 진동, 결합각, 압력, 실행 시간 | DynaMat 평가가 필요해 공개 모델 54개만 표시 |

[공식 메인 화면][home]은 기본 가중치의 CPS를, [결정 안정성 화면][disco]은 F1을 기준으로 정렬합니다. [점수 산식][comb]과 [모델별 입력값][inputs]은 2026년 12월 22일 버전으로 고정했습니다.

<details>
<summary>종합 (CPS) 순위표</summary>

![57개 공개 모델의 CPS, 고유 원형 F1, 전체 구조 RMSD AUC, 열전도도 상대 오차](media/wbm-cps.png)

**CPS = 0.5 × F1 + 0.1 × RMSD AUC + 0.4 × (1 − κ SRME / 2)**

고유 원형 215,488개의 F1과 WBM 전체 256,963개의 RMSD AUC, 포논 103개 구조의 열전도도 오차를 사용합니다. 일부 물질의 F1이나 다른 모델의 열전도도로 빈 항목을 채우지 않습니다.

</details>

<details>
<summary>MD (CMDS) 순위표</summary>

![DynaMat 54개 모델의 CMDS 및 세부 지표](media/wbm-md.png)

[DynaMat 베타][dyna]의 8개 시스템을 각각 20 ps 동안 NVT 조건에서 평가한 공개 결과입니다. [기본 가중치][labels]는 진동 상태 밀도 30%, 결합각 분포 20%, 압력 점수 30%, 속도 20%입니다.

실행 시간에 마우스를 올리면 GPU와 측정 방식을 볼 수 있습니다. 44개는 실측, 10개는 추정이며 GPU 간 속도 차이는 보정하지 않습니다.

Studio의 [MD 속도 측정](md.md)은 별도로 표시합니다. [MD 비교표 생성 코드](../scripts/build_md_ranks.py)

</details>

## 일부 물질만 평가했을 때

**평가 결과 → Matbench Discovery → 순위표 보기**에서 같은 WBM ID로 채점한 공개 모델과 비교하세요. 예제 96개에서 CHGNet의 F1은 0.8000이었습니다.

| 결과 | 어느 물질을 채점했나 | 해석 |
|---|---|---|
| **표본 54위 / 58** | 내 실행과 공개 모델 57개 모두 같은 산화물 96개 | 첫 화면과 표본 순위표에 표시 |
| 42위 / 58 | 내 산화물 96개 점수를 고유 원형 215,488개의 공개 점수표에 단순 대입 | 결과 화면에 별도로 표시하며 WBM 전체 순위를 뜻하지 않음 |

공개 모델의 저장된 예측을 물질 ID로 추려 각 지표를 다시 계산합니다. 구조 최적화는 다시 실행하지 않습니다.

공개 CHGNet은 같은 96개에서 F1 0.8421입니다. 예제는 구조당 80회로 고정하고 공개 모델은 각자 다른 최적화 조건을 사용하므로 같은 모델도 값이 다를 수 있습니다. 96개 중 DFT 기준 안정 물질은 10개뿐입니다. 이 결과로 전체 순위를 추정하기는 어렵습니다.

- 표본 순위는 안정 물질을 양성으로 두고 `2 × TP / (2 × TP + FP + FN)`을 반올림 전에 비교합니다. 계산 실패와 누락은 공식 분류 규칙대로 불안정 예측에 포함합니다. MAE는 유효한 예측만 사용하며 단위는 meV/atom입니다.
- 내 F1이 정의되지 않거나 안정성 미평가이면 순위를 표시하지 않습니다. 물질 ID와 DFT 기준값의 일치 여부 또는 모든 비교 모델의 표본 F1을 확인할 수 없으면 같은 물질 순위는 생략하고 공개 점수 대입임을 명시합니다.
- `scores.json`의 `comparison.matched.models`에 비교 모델별 점수와 순위가 있습니다. CSV의 `matched_f1_rank`는 동일 물질 순위, `sample_f1_rank`는 공식 점수표에 단순 대입한 값입니다.
- [공식 공개 예측 목록](https://github.com/janosh/matbench-discovery/blob/d7c6d09395f2267aaf447d645d45e7b22e1b6508/site/src/lib/parity/energy-parity-manifest.json)의 에너지를 물질별 안정성 판정과 에너지 오차로 변환해 저장했습니다.

[Janosh Riebesell 외, Matbench Discovery](https://doi.org/10.6084/m9.figshare.22715158) 자료를 [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)에 따라 가공했습니다. [재생성 코드](../scripts/build_wbm_decisions.py)와 [비교 코드](../matfm_live/subset.py)를 참고하세요.

## 공식 F1 표와 비교하기

[Matbench Discovery의 F1 내림차순 표](https://matbench-discovery.materialsproject.org/?sort=-F1)에서 **Discovery → Unique Prototypes → Require forces**가 기본 조건입니다. 기준일에 공식 표에 표시된 57개 F1 점수를 순서대로 모두 대조했습니다. 공개 모델 66개 중 에너지만 예측하는 9개는 제외합니다.

예를 들어 공개 CHGNet은 **F1 0.611로 57개 중 56번째**입니다. 같은 점수를 새로 제출한다고 가정하면 대시보드에는 **예상 공동 56위 / 58**이 뜹니다. 표의 행 번호는 동점에도 순서대로 붙지만, 대시보드에서는 [공식 모델별 순위 계산][rank]과 같이 동점을 공동 순위로 처리합니다.

## 등수가 달라지는 이유

- **동점**은 같은 순위입니다. 내 점수보다 좋은 값의 수에 1을 더합니다. 공개 자료에 맞춰 Matbench는 소수점 4자리, WBM 공식 점수표의 F1은 3자리, RMSD AUC는 4자리로 반올림해 비교합니다.
- **Matbench**는 폴드별 점수의 평균을 사용합니다. 과거에 분류 결과만 제출한 모델은 균형 정확도에 포함하고, 확률이 필요한 ROC AUC에서는 제외합니다.
- **[WBM 전체](wbm.md)**에서는 고유 원형과 전체 집합을 각각 채점합니다. 공식 Discovery 화면의 기본 지표는 고유 원형 F1입니다. 이 집합은 MP와 겹치는 구조 원형을 제외하고 WBM의 중복 원형마다 한 구조를 남깁니다. 원소 조합이나 단순 물질 수만으로 선별하지 않습니다.
- **비교 대상**은 힘을 예측하고 해당 지표를 공개한 활성 모델입니다. 전체 F1과 RMSD AUC도 같은 필터를 사용합니다. 공식 화면에서 필터 또는 평가 집합을 바꾸면 등수가 달라질 수 있습니다.

검증에 실패한 기록과 정의되지 않은 지표는 순위를 비웁니다. 각 지표는 독립적입니다. **WBM만 실행하면 CPS와 CMDS는 계산하지 않아요.** 모델과 결과는 외부로 보내지 않습니다. 학습 데이터 중복과 사전학습 조건은 별도로 확인하세요.

## 검증과 재현

| 자료 | 검증 내용 |
|---|---|
| [Matbench 과제별 공개표][mb] | [기본 모델의 13개 과제](matbench.md#검산-범위와-한계)에서 공식 점수 함수와 65개 폴드 × 4개 지표가 일치했습니다. |
| [Discovery 모델 카드][mbd]와 [공식 채점 함수][score] | [CHGNet 0.3.0][chg]의 공개 예측값 256,963개를 재채점해 두 평가 집합의 지표와 건수 26개가 공식 함수와 일치했습니다. 전체 F1은 0.610, 고유 원형 F1은 0.611입니다. 이 검증에는 기존 예측값을 사용했습니다. |

실행 폴더의 `scores.json`에서 `comparison`을 열면 기준일, 출처, 커밋, 비교 대상 수, 동점 수를 확인할 수 있습니다. 순위는 저장소에 포함된 [Matbench 점수표](../matfm_live/data/matbench_ranks.json)와 [Discovery 점수표](../matfm_live/data/discovery_ranks.json)를 읽어 계산합니다. 공식 사이트가 바뀌어도 저장된 결과는 자동으로 갱신되지 않습니다.

- 점수표 생성 코드 [Matbench](../scripts/build_matbench_ranks.py), [Discovery](../scripts/build_discovery_ranks.py)
- 순위 계산 방식 [비교 코드](../matfm_live/ranking.py), [공식 동점 규칙][rank]

[mb]: https://github.com/materialsproject/matbench/tree/b43343d055caacb1c01d0ee30baf1850d09ccdca/docs_src/Leaderboards%20Per-Task
[mbd]: https://github.com/janosh/matbench-discovery/tree/d7c6d09395f2267aaf447d645d45e7b22e1b6508/matbench_discovery/models
[score]: https://github.com/janosh/matbench-discovery/blob/d7c6d09395f2267aaf447d645d45e7b22e1b6508/matbench_discovery/metrics/discovery.py
[chg]: https://github.com/janosh/matbench-discovery/blob/d7c6d09395f2267aaf447d645d45e7b22e1b6508/matbench_discovery/models/chgnet/chgnet-0.3.0.yml
[rank]: https://github.com/janosh/matbench-discovery/blob/d7c6d09395f2267aaf447d645d45e7b22e1b6508/site/src/lib/rankings.ts

[home]: https://github.com/janosh/matbench-discovery/blob/d7c6d09395f2267aaf447d645d45e7b22e1b6508/site/src/routes/+page.svelte
[disco]: https://github.com/janosh/matbench-discovery/blob/d7c6d09395f2267aaf447d645d45e7b22e1b6508/site/src/routes/benchmarks/discovery/+page.svelte
[dyna]: https://github.com/janosh/matbench-discovery/blob/d7c6d09395f2267aaf447d645d45e7b22e1b6508/site/src/routes/benchmarks/md/+page.svelte
[comb]: https://github.com/janosh/matbench-discovery/blob/d7c6d09395f2267aaf447d645d45e7b22e1b6508/site/src/lib/combined-scores.svelte.ts
[inputs]: https://github.com/janosh/matbench-discovery/blob/d7c6d09395f2267aaf447d645d45e7b22e1b6508/site/src/lib/models.svelte.ts
[labels]: https://github.com/janosh/matbench-discovery/blob/d7c6d09395f2267aaf447d645d45e7b22e1b6508/site/src/lib/labels.ts
