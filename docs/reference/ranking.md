# 내 모델의 예상 순위 읽기

**평가 결과**에서 벤치마크에 따라 순위를 확인하세요.

- **Matbench**는 과제별 평균 점수 아래에 예상 순위가 나와요.
- **Matbench Discovery → 순위표 보기**를 누르세요. WBM 일부만 평가했다면 같은 물질로 비교한 **표본 순위**를 보세요.

**2026년 12월 22일 기준** 과제와 지표가 같은 공개 점수에 내 결과를 추가해요. 강철 항복 강도에서 ExtraTrees의 MAE(78.9599 MPa)보다 낮은 공개 모델은 16개 중 2개라 **예상 3위 / 17**이에요.

<details>
<summary>과제별 순위 표시 조건과 비교 모델 수</summary>

| 비교 지표 | 순위가 표시되는 조건 | 공개 모델 수 | 좋은 방향 |
|---|---|---:|---|
| Matbench 회귀 MAE | 과제별 공식 5개 폴드 완료 | 16~20 | 낮을수록 |
| Matbench 분류 ROC AUC | 5개 폴드의 금속 또는 완전 비정질 형성 확률로 채점 | 4~8 | 높을수록 |
| Matbench 분류 균형 정확도 | 5개 폴드의 분류 판정으로 채점 | 9~15 | 높을수록 |
| WBM 산화물 예제와 표본 F1 | 같은 물질을 다시 채점한 참고 순위 | 57 | 높을수록 |
| **WBM 고유 원형 F1** | 256,963개 검증 후 고유 원형 215,488개 채점 | 57 | 높을수록 |
| WBM 전체 F1 | 256,963개 검증 완료 | 57 | 높을수록 |
| WBM RMSD AUC | WBM 전체 평가에서 한 물질 이상에 대해 RMSD 계산 완료 | 57 | 높을수록 |

</details>

## 지표별 순위

WBM에서 지표별 순위를 누르면 해당 순위표가 열려요. 열 제목을 누르면 좋은 점수부터 정렬되고 다시 누르면 순서가 바뀌어요. 점수가 없는 모델은 해당 지표에서만 빠져요.

| 화면 | 비교하는 값 | 내 결과 |
|---|---|---|
| **WBM** | 안정성 F1, 에너지 MAE, 정밀도, 재현율, 정확도 | 같은 물질을 평가한 57개 공개 모델과 비교 |
| **종합 (CPS)** | 고유 원형 F1, 구조 일치도, 열전도도 | 전체 WBM과 포논 결과가 필요해 공개 모델 57개만 표시 |
| **MD (CMDS)** | 진동, 결합각, 압력, 실행 시간 | DynaMat 평가가 필요해 공개 모델 54개만 표시 |

공식 메인 화면에서는 종합 점수(CPS) 순으로, 결정 안정성 화면에서는 F1 순으로 정렬해요.

<details>
<summary>종합 (CPS) 순위표</summary>

![57개 공개 모델의 CPS, 고유 원형 F1, 전체 구조 RMSD AUC, 열전도도 상대 오차](../media/wbm-cps.png)

**CPS = 0.5 × F1 + 0.1 × RMSD AUC + 0.4 × (1 − κ SRME / 2)**

고유 원형 215,488개의 F1, WBM 전체 256,963개의 RMSD AUC, 포논 103개 구조의 열전도도 오차를 써요. 표본 F1이나 다른 모델의 열전도도로 빈 항목을 채우지 않아요.

</details>

<details>
<summary>MD (CMDS) 순위표</summary>

![DynaMat 54개 모델의 CMDS 및 세부 지표](../media/wbm-md.png)

[DynaMat 베타][dyna]의 8개 시스템을 각각 20 ps 동안 NVT 조건에서 평가한 결과예요. [기본 가중치][labels]는 진동 상태 밀도 30%, 결합각 분포 20%, 압력 점수 30%, 속도 20%예요.

실행 시간에 마우스를 올려 GPU와 측정 방식을 확인하세요. 44개는 실측, 10개는 추정이며 GPU 간 속도 차이는 보정하지 않아요. Studio의 [MD 속도 측정](md.md)은 별도로 표시해요. [MD 비교표 생성 코드](../../scripts/build_md_ranks.py)

</details>

## 일부 물질만 평가했을 때

산화물 예제 96개에서 CHGNet의 F1은 0.8000이에요. 같은 점수도 비교 대상에 따라 순위가 달라져요.

| 결과 | 어느 물질을 채점했나 | 해석 |
|---|---|---|
| **표본 순위 54위 / 58** | 내 실행과 공개 모델 57개 모두 같은 산화물 96개 | 첫 화면과 표본 순위표에 표시 |
| 42위 / 58 | 내 산화물 96개 점수를 고유 원형 215,488개의 공개 점수표에 단순 대입 | 결과 화면에 별도로 표시하며 WBM 전체 순위를 뜻하지 않음 |

표본 순위는 공개 모델의 저장된 예측에서 같은 WBM ID만 골라 다시 채점해요. 구조 최적화를 다시 실행하지는 않아요. 예제는 구조당 80회로 고정하지만 공개 모델은 최적화 조건이 달라요. 같은 96개에서 공개 CHGNet의 F1은 0.8421이에요.

96개 중 DFT 기준 안정 물질은 10개뿐이에요. **표본 순위로 전체 순위를 추정하기는 어려워요.**

<details>
<summary>표본 순위가 없을 때와 저장된 점수 읽기</summary>

- 내 F1이 정의되지 않거나 안정성을 평가하지 않으면 순위를 표시하지 않아요. 물질 ID와 DFT 기준값의 일치 여부나 모든 비교 모델의 표본 F1을 확인할 수 없으면 표본 순위를 생략하고 공개 점수 대입임을 밝혀요.
- 안정 물질을 양성으로 두고 F1은 `2 × TP / (2 × TP + FP + FN)`을 반올림 전에 비교해요. 계산 실패와 누락은 공식 분류 규칙대로 불안정 예측에 포함해요. MAE는 유효한 예측만 쓰며 단위는 meV/atom이에요.
- `scores.json`의 `comparison.matched.models`에서 모델별 점수와 순위를 확인하세요. CSV의 `matched_f1_rank`는 같은 물질로 비교한 순위, `sample_f1_rank`는 공식 점수표에 단순 대입한 순위예요.
- [공식 공개 예측 목록](https://github.com/janosh/matbench-discovery/blob/d7c6d09395f2267aaf447d645d45e7b22e1b6508/site/src/lib/parity/energy-parity-manifest.json)의 에너지를 물질별 안정성 판정과 에너지 오차로 변환해 저장했어요.

[Janosh Riebesell 외, Matbench Discovery](https://doi.org/10.6084/m9.figshare.22715158) 자료를 [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)에 따라 가공했어요. [재생성 코드](../../scripts/build_wbm_decisions.py)와 [비교 코드](../../matfm_live/subset.py)를 참고하세요.

</details>

## 공식 F1 표와 비교하기

[Matbench Discovery의 F1 내림차순 표](https://matbench-discovery.materialsproject.org/?sort=-F1)에서 기본 조건인 **Discovery → Unique Prototypes → Require forces**를 확인하세요. 공개 모델 66개 중 에너지만 예측하는 9개를 뺀 57개의 F1을 기준일에 공식 표 순서대로 대조했어요.

공개 CHGNet은 **F1 0.611로 57개 중 56번째**예요. 같은 점수를 추가하면 **예상 공동 56위 / 58**이 돼요. 공식 표는 동점에도 행 번호를 순서대로 붙이고, MatEval Live는 [공식 모델별 순위 계산][rank]에 따라 공동 순위를 표시해요.

## 등수가 달라지는 이유

- **동점**은 공동 순위예요. 내 점수보다 좋은 값의 수에 1을 더해요. 공식 점수표에 맞춰 Matbench는 소수점 4자리, WBM F1은 3자리, RMSD AUC는 4자리로 반올림해요.
- **Matbench**는 폴드별 점수를 평균해요. 분류 결과만 제출한 모델은 균형 정확도에 포함하고 확률이 필요한 ROC AUC에서는 제외해요.
- **WBM 전체**는 고유 원형과 전체 집합을 각각 채점해요. 공식 Discovery 화면의 기본 지표는 고유 원형 F1이에요. MP와 겹치는 구조 원형을 제외하고 WBM의 중복 원형마다 한 구조를 남겨요. 원소 조합이나 물질 수만으로 선별하지 않아요.
- **비교 대상**은 힘을 예측하고 해당 지표를 공개한 활성 모델이에요. 전체 F1과 RMSD AUC에도 같은 필터를 써요. 공식 화면의 필터나 평가 집합을 바꾸면 등수가 달라질 수 있어요.

검증에 실패한 기록과 정의되지 않은 지표는 순위를 비워 둬요. 지표는 서로 독립적이에요. <strong>WBM만 (기본 2개)</strong>를 선택하면 CPS와 CMDS는 계산하지 않아요. 모델과 결과는 외부로 보내지 않아요. 학습 데이터 중복과 사전학습 조건은 따로 확인하세요.

## 검증과 재현

| 자료 | 검증 내용 |
|---|---|
| [Matbench 과제별 공개표][mb] | [기본 모델의 13개 과제](matbench.md#검산-범위와-한계)에서 65개 폴드 × 4개 지표가 공식 점수 함수와 일치했어요. |
| [Discovery 모델 카드][mbd]와 [공식 채점 함수][score] | [CHGNet 0.3.0][chg]의 기존 공개 예측 256,963개를 재채점했어요. 두 평가 집합의 지표와 건수 26개가 공식 함수와 일치했어요. 전체 F1은 0.610, 고유 원형 F1은 0.611이에요. |

실행 폴더의 `scores.json`에서 `comparison`을 열면 기준일, 출처, 커밋, 비교 모델 수, 동점 수가 나와요. 공식 사이트가 바뀌어도 저장된 결과는 자동으로 갱신되지 않아요.

<details>
<summary>공식 순위표와 점수 계산 코드</summary>

- 공식 순위표 [종합][home], [결정 안정성][disco]
- 2026년 12월 22일 기준 [점수 산식][comb]과 [모델별 입력값][inputs]
- 저장된 점수표 [Matbench](../../matfm_live/data/matbench_ranks.json), [Discovery](../../matfm_live/data/discovery_ranks.json)
- 점수표 생성 코드 [Matbench](../../scripts/build_matbench_ranks.py), [Discovery](../../scripts/build_discovery_ranks.py)
- [순위 계산 코드](../../matfm_live/ranking.py)

</details>

<details>
<summary>Matbench Discovery 모델 카드에서 공개 점수만 읽기</summary>

공개 모델의 보고값만 확인하려면 로컬 YAML 파일을 읽으세요. 모델 실행이나 재평가, 순위 계산, 외부 제출 없이 선택한 지표만 표시해요.

```bash
python -m pip install "PyYAML>=6"
python -m matfm_live.discovery_import chgnet-0.3.0.yml
```

첫 번째 명령으로 의존성을 설치한 뒤 [모델 카드 저장소](https://github.com/janosh/matbench-discovery/tree/main/matbench_discovery/models)에서 내려받은 파일을 두 번째 명령에 지정합니다. JSON에 모델명, 버전, 파일명, 원본 바이트의 SHA-256과 참조 링크를 기록합니다. 해시 일치는 같은 파일임을 보여줍니다. 측정의 정확성이나 출처의 진위까지 입증하지는 않습니다.

| 그룹 | 카드 필드 | 읽는 값 |
|---|---|---|
| 안정성 | `discovery.full_test_set`, `discovery.unique_prototypes` | 전체와 고유 원형의 F1, DAF, 정밀도, 재현율, 정확도, MAE, RMSE, R², 누락 수 |
| 구조 최적화 | `geo_opt` | RMSD AUC와 허용 오차별 대칭 일치 |
| 포논과 열전도도 | `phonons.kappa_103` | κ SRME, κ SRE, κ SRD, 실패 및 허수 모드 비율, 스펙트럼 W₁ |
| 분자동역학 | `md` | 에너지, 힘, RDF, ADF, vDOS, 압력 관련 오차와 시스템 수 |
| 이원자 분자 | `diatomics` | PBE 기준 에너지, 힘, 결합 길이, 우물 깊이, 반발벽 거리, 진동 파수 오차 |

원본 데이터의 단위와 값을 그대로 사용합니다. 예를 들어 안정성 MAE는 eV/atom이고 MD 에너지 RMSE는 meV/atom입니다. 단위 없는 비율은 0~1이고 백분율 필드에만 %를 표시합니다. 누락된 값과 문자열 상태 표시는 제외합니다. 해석할 숫자가 없는 카드는 거부합니다. 부분집합, 평가 예산, 모델 버전이 다를 수 있으므로 현재 실행과의 성능 차이를 직접 계산하지 않습니다.

파일 제한은 512 KiB이며 중복 키, 별칭, 과도한 중첩, 임의 객체 생성과 유효 범위를 벗어난 숫자를 거부합니다. 파일 내부의 URL을 요청하지 않고 저자나 연락처도 가져오지 않습니다.

[고정 버전 CHGNet 예시](https://github.com/janosh/matbench-discovery/blob/1f25494788859291a5e6b071c9a2e1aa8b3607cf/matbench_discovery/models/chgnet/chgnet-0.3.0.yml)와 SHA-256이 일치하는 경우 해당 커밋을 참조합니다. 다른 파일은 공식 모델 디렉터리의 일반 링크와 파일명, 해시만 제공합니다.

</details>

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
