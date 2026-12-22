# Matbench Discovery 모델 카드 참조

공개된 모델의 보고값을 실험 기록과 분리해 표시합니다. 로컬 YAML 한 파일에서 선택한 지표만 읽습니다. 이 과정에는 모델 실행, 공식 데이터셋 재평가, 순위 계산, 제출이 포함되지 않습니다.

```bash
python -m pip install "PyYAML>=6"
python -m matfm_live.discovery_import chgnet-0.3.0.yml
```

첫 번째 명령으로 의존성을 설치한 뒤 [모델 카드 저장소](https://github.com/janosh/matbench-discovery/tree/main/matbench_discovery/models)에서 내려받은 파일을 두 번째 명령에 지정합니다. JSON에 모델명, 버전, 파일명, 원본 바이트의 SHA-256과 참조 링크를 기록합니다. 해시 일치는 같은 파일임을 보여줍니다. 측정의 정확성이나 출처의 진위까지 입증하지는 않습니다.

| 그룹 | 카드 필드 | 읽는 값 |
|---|---|---|
| 안정성 | `discovery.full_test_set`, `discovery.unique_prototypes` | 전체와 고유 구조 원형의 F1, DAF, 정밀도, 재현율, 정확도, MAE, RMSE, R², 누락 수 |
| 구조 최적화 | `geo_opt` | RMSD AUC와 허용 오차별 대칭 일치 |
| 포논과 열전도도 | `phonons.kappa_103` | κ SRME, κ SRE, κ SRD, 실패 및 허수 모드 비율, 스펙트럼 W₁ |
| 분자동역학 | `md` | 에너지, 힘, RDF, ADF, vDOS, 압력 관련 오차와 시스템 수 |
| 이원자 분자 | `diatomics` | PBE 기준 에너지, 힘, 결합 길이, 우물 깊이, 반발벽 거리, 진동 파수 오차 |

원본 데이터의 단위와 값을 그대로 사용합니다. 예를 들어 안정성 MAE는 eV/atom이고 MD 에너지 RMSE는 meV/atom입니다. 단위 없는 비율은 0~1이고 백분율 필드에만 %를 표시합니다. 누락된 값과 문자열 상태 표시는 제외합니다. 해석할 숫자가 없는 카드는 거부합니다. 부분집합, 평가 예산, 모델 버전이 다를 수 있으므로 현재 실행과의 성능 차이를 직접 계산하지 않습니다.

파일 제한은 512 KiB이며 중복 키, 별칭, 과도한 중첩, 임의 객체 생성과 유효 범위를 벗어난 숫자를 거부합니다. 파일 내부의 URL을 요청하지 않고 저자나 연락처도 가져오지 않습니다.

[고정 버전 CHGNet 예시](https://github.com/janosh/matbench-discovery/blob/1f25494788859291a5e6b071c9a2e1aa8b3607cf/matbench_discovery/models/chgnet/chgnet-0.3.0.yml)와 SHA-256이 일치하는 경우 해당 커밋을 참조합니다. 다른 파일은 공식 모델 디렉터리의 일반 링크와 파일명, 해시만 제공합니다.
