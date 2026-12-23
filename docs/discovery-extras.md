# Discovery 5개 과제 실행 방법

기본 설정인 **WBM만**에서는 WBM 데이터를 쓰는 **결정 안정성**과 **구조 최적화**를 실행해요. **전체 과제**를 선택하면 이원자 분자, 분자동역학, 포논과 열전도도까지 5개를 모두 실행해요.

[![기본 2개에서 5개로 바꾸고 과제별 결과를 읽는 방법](media/discovery-extras-174433a083.webp)](https://github.com/ssmjun/matfm-live/raw/refs/heads/main/docs/media/MatEval-Discovery-Extras.mp4?v=de271fdab6)

[Discovery 5개 과제 실행 방법 (MP4, 36초)](https://github.com/ssmjun/matfm-live/raw/refs/heads/main/docs/media/MatEval-Discovery-Extras.mp4?v=de271fdab6)

## Studio에서 실행하기

1. **실험 실행**에서 **Matbench Discovery**를 켜세요.
2. **Discovery 과제 선택**에서 **전체 과제**(5개)를 선택하세요.
3. **WBM 평가 범위**를 정하세요. **산화물 예제**를 고르면 5개 과제를 모두 소규모로 실행해요.
4. **평가 시작**을 누르세요. 각 과제를 시작할 때 필요한 파일이 없으면 서버가 자동으로 내려받아요. 이미 받은 파일은 검증한 뒤 다시 사용해요.

![Studio 실행 순서. ① Matbench Discovery 켜기 → ② 전체 과제(5개) 선택 → ③ WBM 평가 범위에서 산화물 예제 선택 → ④ 평가 시작](media/studio-discovery.png)

별도의 점검 명령은 필요 없어요. 설치 없이 여는 HTML 데모에서는 저장된 예제만 볼 수 있어요.

## 과제별 데이터 규모

| 과제 | 산화물 예제 | WBM 일부 직접 지정 또는 전체 |
| --- | --- | --- |
| 결정 안정성 | 산화물 1~96개 | 선택한 WBM 물질 |
| 구조 최적화 | 같은 산화물 | 같은 WBM 물질 |
| 이원자 분자 | H₂, O₂, Si₂ | 87종 |
| 분자동역학 | 구리 100스텝 | DynaMat 8개 시스템에서 각각 20 ps |
| 포논과 열전도도 | MgO 1개 | PhononDB 103개 |

**전체 과제**는 실행할 과제 수를 정해요. **WBM 평가 범위 → 전체**는 WBM 물질 256,963개를 모두 사용한다는 뜻이에요. **일부 직접 지정**으로 WBM 물질 수를 줄여도 추가 과제 3개는 전체 데이터를 사용해요.

## 과제별 결과

영상의 **WBM MAE 37.8766 meV/atom**은 산화물 3개에서 모델 예측이 DFT 기준값과 평균적으로 얼마나 달랐는지 보여줘요. 5개를 함께 실행해도 이 값은 DFT와 비교할 수 있는 WBM 물질만으로 계산해요.

| 추가 과제 | 영상 속 결과 |
| --- | --- |
| 이원자 분자 | 원자 사이 거리에 따라 에너지가 어떻게 바뀌는지 PBE 기준 곡선과 비교해요. |
| 분자동역학 | 구리의 평균 온도는 998.54 K였어요. 기준 궤적을 받지 못해 모델과 기준의 차이는 비워 뒀어요. |
| 포논과 열전도도 | MgO의 300 K 열전도도는 DFT 기준 47.93 W/(m K), 모델 예측 21.36 W/(m K)였어요. 작은 예제라 계산 격자의 영향도 있어요. |

**일부 완료**가 뜨면 해당 과제의 설명을 확인하세요. 계산을 마친 다른 과제의 결과는 그대로 남아요.

포논 과제에서는 총 열전도도를 비교해요. 공식 종합 점수 CPS에 쓰이는 모드별 열전도도 오차는 계산하지 않아요.

## 서버에서 데이터 다운로드가 안 될 때

**HTTP 403**은 다운로드 요청이 거절됐다는 뜻이에요. 서버에서 Figshare에 접속할 수 있는지 확인하세요. 다른 과제에서 이미 계산한 결과는 그대로 남아요.

<details>
<summary><strong>기준 파일과 설치 상태 미리 점검하기</strong> (선택)</summary>

긴 계산을 시작하기 전에 서버에서 파일을 받을 수 있는지 확인하려면, 저장소 폴더에서 모델을 실행할 Python 환경을 열고 아래 명령을 실행하세요.

```bash
python -m matfm_live check-discovery
```

모델 계산 없이 필요한 패키지와 기준 파일을 확인해요. 없는 파일은 내려받고 체크섬을 대조해요. [기본 파일 7개](https://doi.org/10.6084/m9.figshare.22715158.v46)는 총 약 333 MB예요. 모델 가중치와 계산 결과를 저장할 공간은 별도로 필요해요.

- **서버에 인터넷이 연결되지 않은 경우**에는 다른 컴퓨터에서 먼저 점검을 마치세요. `~/.cache/matfm_live` 아래 `wbm`과 `discovery` 두 폴더를 서버의 같은 위치로 복사하세요. `MATFM_CACHE`를 설정했다면 그 경로를 사용하세요. 서버에서 `python -m matfm_live check-discovery --offline`으로 파일을 확인할 수 있어요.
- **패키지가 빠진 경우**에는 [기본 설치 방법](first-run.md#설치)을 확인하세요. [모델별 Python 환경](public-models.md)을 분리했다면 실제로 계산을 돌리는 환경에도 패키지를 설치하세요.

점검 명령은 모델의 원소 지원 범위, GPU 메모리, 계산 수렴 여부까지 검사하지 않아요. 에너지와 힘, 응력을 지원하는지 작은 예제로 확인하세요. 에너지 기준이 맞아야 WBM 결정 안정성도 채점할 수 있어요.

</details>

## 실행 명령과 계산 기준

<details>
<summary><strong>터미널에서 예제나 전체 평가 실행하기</strong></summary>

작은 예제부터 시작해요.

```bash
python -m matfm_live run --model chgnet --suite discovery --discovery-tasks all --wbm-scope preview --limit 3 --steps 80 --out runs/discovery-preview
```

전체 규모로 실행하려면 아래 명령을 사용하세요. 특히 WBM 256,963개와 분자동역학, 열전도도 계산은 오래 걸릴 수 있어요.

```bash
python -m matfm_live run --model chgnet --suite discovery --discovery-tasks all --wbm-scope full --headless --out runs/discovery-full
```

기본값은 `--discovery-tasks wbm`입니다. WBM 점수와 원본 예측은 `scores.json`과 `discovery.jsonl`에 남습니다. `discovery-tasks.json`에서 추가 과제별 수치와 비교 건수, 실패한 시료 ID를 확인할 수 있습니다. 화면의 점수 CSV와 JSON 내보내기에도 추가 지표가 들어갑니다. 일부 과제를 마치지 못하면 실행한 결과를 보존하고 종료 코드 1을 반환합니다.

</details>

<details>
<summary><strong>과제별 계산 방법과 데이터 출처 확인하기</strong></summary>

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

</details>
