# Discovery의 추가 과제

실행 설정에서 **전체 과제**를 선택하면 WBM 결과에 세 가지 계산을 더합니다. 상단 MAE는 DFT 기준값과 모델 예측값을 모두 갖춘 WBM 시료만으로 계산합니다. 아래 결과는 단위와 대상이 서로 달라 상단 MAE에 섞지 않습니다.

| 과제 | 산화물 예제와 함께 실행 | 예제 외 실행 |
| --- | --- | --- |
| 포논과 격자 열전도도 | MgO 1종, 축소한 격자 | PhononDB 103개 |
| 분자동역학 | 구리 100단계 | DynaMat 8개 시스템, 각각 20 ps |
| 이원자 분자 | H₂, O₂, Si₂ | 동종 이원자 분자 87종 |

WBM 표본 수를 제한해도 예제 외 실행에서는 추가 과제의 전체 데이터를 사용합니다. 처음에는 짧은 예제로 모델 호환성과 계산 시간을 확인하세요. 열전도도와 MD의 전체 계산에는 큰 기준 파일과 장시간의 모델 추론이 필요합니다.

## 실행과 결과 저장

Studio에서 **Matbench Discovery → 전체 과제 → 산화물 예제**를 선택하거나 아래 명령을 실행하세요. 기본값은 `--discovery-tasks wbm`입니다.

```bash
python -m pip install -e ".[all]"
python -m matfm_live run --model chgnet --suite discovery --discovery-tasks all --wbm-scope preview --limit 3 --steps 80 --out runs/discovery-preview
```

WBM의 점수와 원본 예측은 기존 `scores.json`과 `discovery.jsonl`에 남습니다. `discovery-tasks.json`은 추가 과제별 수치와 비교 건수, 실패한 시료 ID를 담습니다. 같은 폴더의 기록을 `report`로 다시 열면 모델과 실행 시각 등 실행 정보가 일치하는 경우에만 합쳐 보여줍니다. 화면의 점수 CSV와 JSON 내보내기에는 추가 지표도 담깁니다.

기준 자료를 받지 못하거나 일부 시료가 실패하면 계산된 결과를 보존합니다. Studio는 일부 완료 상태를 표시하고 터미널 실행은 종료 코드 1을 반환합니다. 구리 예제에서 기준 궤적이 없으면 모델의 온도와 압력만 보여줍니다. 전체 데이터는 `MATFM_CACHE` 아래 `discovery` 폴더에 저장하며 기본 경로는 `~/.cache/matfm_live/discovery`입니다.

## 포논과 열전도도

모델이 변위 구조에서 예측한 힘으로 2차와 3차 힘 상수를 구하고 phono3py의 Wigner 수송 계산으로 300 K 격자 열전도도를 구합니다. 예제는 격자 상수 4.212 Å인 암염 구조 MgO를 재구성해 2 × 2 × 2 초격자와 4 × 4 × 4 메쉬로 계산합니다. mp-1265의 DFT 기준값 47.9311 W/(m K)과의 차이에는 격자 설정의 영향도 포함됩니다.

전체 계산에는 [PhononDB 구조](https://figshare.com/files/52179965)별 초격자와 메쉬, [PBE 열전도도 기준](https://figshare.com/files/68221426)을 사용합니다. 기준 구조는 그대로 두고 변위 0.03 Å를 적용합니다. 허수 진동수가 나타나거나 계산에 실패한 구조는 오류 기록에 남기며 해당 구조를 평균에서 제외합니다.

대칭 상대 차이는 `2 × (모델값 - DFT값) / (모델값 + DFT값)`입니다. 양수면 모델이 더 크게 예측했습니다. 여러 시료에서는 시료별 차이의 평균과 절댓값의 평균을 함께 제공합니다. 모드별 열전도도 오차 SRME와 공식 CPS는 산출하지 않습니다.

## 분자동역학

[DynaMat v1.0](https://figshare.com/files/72655123)의 8개 평가 시스템에서 기준 초기 구조와 온도에 맞춰 1 fs 간격으로 NVT를 실행합니다. 시드 0과 고정한 질량중심을 사용합니다. 기준과 겹치는 시간 중 처음 1 ps 또는 공통 구간의 25% 중 더 짧은 구간을 뺀 뒤 원자 간 거리 분포, 결합각 분포, 진동 상태밀도와 압력을 비교합니다. 분포 오차는 백분율입니다.

CMDS는 8개 시스템에서 압력을 포함한 비교가 모두 가능할 때만 표시합니다. 진동 상태밀도 30%, 결합각 20%, 압력 30%, 이 장비에서 측정한 실행 시간 20%를 반영하므로 사용한 장비에 따라 달라집니다. 예제에서 기준 파일을 받을 수 없으면 구리 결정의 온도와 지원되는 경우 압력만 측정합니다. 이 경우 기준과 비교한 점수는 비워 둡니다. [MD 속도 측정](md.md)은 별도로 실행할 수 있습니다.

## 이원자 분자

[Matbench Discovery의 PBE 기준 곡선](https://figshare.com/files/70956786)에서 거리와 에너지만 추출한 파일을 포함합니다. 원본 92종에서 Po, At, Rn, Fr, Ra를 제외합니다. 거리 6 Å의 에너지보다 5 eV 이내로 높은 첫 지점부터 6 Å까지의 기준 거리를 사용하고, 간격이 0.2 Å를 넘으면 분할합니다. 한 변이 50 Å인 셀에서 계산한 모델 곡선과 기준 곡선은 각각 마지막 지점의 에너지를 빼서 맞춥니다. 공통 거리 200점에 선형 보간해서 평균 절대 오차를 구하고 계산 가능한 분자별 결과를 동일 가중치로 평균합니다. 단위는 분자당 eV입니다.

## 데이터 출처와 해석

[Matbench Discovery](https://github.com/janosh/matbench-discovery/tree/d7c6d09395f2267aaf447d645d45e7b22e1b6508)의 [기준 데이터 목록](https://github.com/janosh/matbench-discovery/blob/d7c6d09395f2267aaf447d645d45e7b22e1b6508/matbench_discovery/data-files.yml)과 평가 코드를 참고했습니다. 이원자 분자 데이터는 [원본 출처](https://github.com/janosh/matbench-discovery/blob/d7c6d09395f2267aaf447d645d45e7b22e1b6508/site/src/lib/diatomics-dft.readme.md)에 기재된 Matbench Discovery 기여자들의 자료를 축약했습니다. [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)을 따릅니다. 외부 기준 파일은 내려받고 나서 체크섬을 대조하고 다음 실행에서 재사용합니다.

이 화면의 측정값은 로컬 모델을 진단하는 데 사용하세요. 추가 과제 결과를 해석할 때는 비교한 시료 수와 계산에 실패한 시료도 함께 확인하세요.
