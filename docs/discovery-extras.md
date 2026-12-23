# Discovery 5개 과제 실행 방법

5개 과제를 모두 소규모로 실행하려면 <strong>전체 과제 (5개)</strong>와 **산화물 예제**를 함께 고르세요.

## Studio에서 실행하기

1. **실험 실행 → 평가 범위**에서 **Matbench Discovery**를 켜세요.
2. **Discovery 과제 선택**에서 <strong>전체 과제 (5개)</strong>를 고르세요.
3. **WBM 평가 범위**를 **산화물 예제**로 두고 **물질 수**를 3개로 줄이세요.
4. **평가 시작**을 누르세요.

![Studio 실행 순서. ① Matbench Discovery 켜기 → ② 전체 과제 (5개) 선택 → ③ WBM 평가 범위에서 산화물 예제 선택 → ④ 평가 시작](media/studio-discovery.png)

별도 점검 명령은 필요 없어요. 과제마다 서버가 필요한 파일을 내려받고, 이미 받은 파일은 검증한 뒤 재사용해요. HTML 데모에서는 저장된 예제만 볼 수 있어요.

<details>
<summary>실행부터 결과 확인까지 영상으로 보기 (36초)</summary>

![기본 2개에서 5개로 바꾸고 과제별 결과를 읽는 방법](media/discovery-extras-174433a083.webp)

[Discovery 5개 과제 실행 방법 (MP4, 36초)](https://github.com/ssmjun/matfm-live/raw/refs/heads/main/docs/media/MatEval-Discovery-Extras.mp4?v=de271fdab6)

</details>

## 과제별 데이터 규모

<strong>WBM만 (기본 2개)</strong>를 고르면 결정 안정성과 구조 최적화를 평가해요. <strong>전체 과제 (5개)</strong>를 고르면 나머지 3개 과제도 함께 실행해요.

| 과제 | 산화물 예제 | 일부 직접 지정 또는 전체 |
| --- | --- | --- |
| 결정 안정성 | 산화물 1~96개 | 선택한 WBM 물질 |
| 구조 최적화 | 같은 산화물 | 같은 WBM 물질 |
| 이원자 분자 | H₂, O₂, Si₂ | 87종 |
| 분자동역학 | 구리 100스텝 | DynaMat 8개 시스템에서 각각 20 ps |
| 포논과 열전도도 | MgO 1개 | PhononDB 103개 |

**WBM 평가 범위 → 전체**는 물질 256,963개를 뜻해요. **일부 직접 지정**으로 물질 수를 줄여도 추가 과제 3개는 전체 데이터를 써요.

## 과제별 결과

**평가 결과 → Matbench Discovery**에서 **추가 과제 예제**를 확인하세요. **일부 직접 지정**이나 **전체**로 실행하면 **추가 과제**로 표시돼요.

**WBM MAE**는 DFT와 비교할 수 있는 WBM 물질만으로 계산해요. 영상에서 산화물 3개의 평균 절대 오차는 **37.8766 meV/atom**이에요.

| 추가 과제 | 영상 속 결과 |
| --- | --- |
| 이원자 분자 | 원자 사이 거리에 따라 에너지가 어떻게 바뀌는지 PBE 기준 곡선과 비교해요. |
| 분자동역학 | 구리의 평균 온도는 998.54 K였어요. 기준 궤적을 받지 못해 모델과 기준의 차이는 비워 뒀어요. |
| 포논과 열전도도 | MgO의 300 K 열전도도는 DFT 기준 47.93 W/(m K), 모델 예측 21.36 W/(m K)였어요. 작은 예제라 계산 격자의 영향도 있어요. |

**일부 완료**가 뜨면 해당 과제의 설명을 확인하세요. 다른 과제의 결과는 그대로 남아요.

포논 과제에서는 총 열전도도를 비교해요. 공식 종합 점수 CPS에 쓰이는 모드별 열전도도 오차는 계산하지 않아요.

## 서버에서 데이터 다운로드가 안 될 때

**HTTP 403**이 뜨면 다운로드 요청이 거절된 거예요. 서버에서 Figshare에 접속할 수 있는지 확인하세요.

<details>
<summary><strong>기준 파일과 설치 상태 미리 점검하기</strong> (선택)</summary>

저장소 폴더에서 모델을 실행할 Python 환경을 열고 다음 명령을 실행하세요.

```bash
python -m matfm_live check-discovery
```

모델 계산 없이 필요한 패키지와 기준 파일을 확인해요. 없는 파일은 내려받고 체크섬을 대조해요. [기본 파일 7개](https://doi.org/10.6084/m9.figshare.22715158.v46)는 총 약 333 MB예요. 모델 가중치와 계산 결과를 저장할 공간은 별도로 필요해요.

- **오프라인 서버**라면 다른 컴퓨터에서 먼저 점검하세요. `~/.cache/matfm_live` 아래 `wbm`과 `discovery` 폴더를 서버의 같은 위치로 복사하세요. `MATFM_CACHE`를 설정했다면 그 경로를 쓰세요. 서버에서 `python -m matfm_live check-discovery --offline`으로 확인하세요.
- **패키지가 빠졌다면** 실제 계산에 쓰는 Python 환경에서 `python -m pip install -e ".[discovery-all]"`을 실행하세요.

점검 명령은 모델의 원소 지원 범위, GPU 메모리, 계산 수렴 여부까지 검사하지 않아요. 에너지와 힘, 응력을 지원하는지 작은 예제로 확인하세요. 에너지 기준이 맞아야 WBM 결정 안정성도 채점할 수 있어요.

</details>

## 실행 명령과 계산 기준

<details>
<summary><strong>터미널에서 예제나 전체 평가 실행하기</strong></summary>

산화물 3개로 시작하세요.

```bash
python -m matfm_live run --model chgnet --suite discovery --discovery-tasks all --wbm-scope preview --limit 3 --steps 80 --out runs/discovery-preview
```

전체 평가는 WBM 256,963개와 분자동역학, 열전도도 계산에 시간이 오래 걸려요.

```bash
python -m matfm_live run --model chgnet --suite discovery --discovery-tasks all --wbm-scope full --headless --out runs/discovery-full
```

기본값은 `--discovery-tasks wbm`이에요. 일부 과제를 마치지 못하면 결과를 보존하고 종료 코드 1을 반환해요.

- `scores.json`과 `discovery.jsonl`에서 WBM 점수와 원본 예측을 확인하세요.
- `discovery-tasks.json`에서 추가 과제의 지표와 비교 건수, 실패한 시료 ID를 확인하세요. 화면에서 내보낸 점수 CSV와 JSON에도 추가 지표가 들어가요.

</details>

<details>
<summary><strong>과제별 계산 방법과 데이터 출처 확인하기</strong></summary>

## 포논과 열전도도

변위 구조에서 모델이 예측한 힘으로 2차와 3차 힘 상수를 구해요. 이어서 phono3py의 Wigner 수송 계산으로 300 K 격자 열전도도를 구해요.

- **예제**는 격자 상수 4.212 Å인 암염 구조 MgO를 재구성해 2 × 2 × 2 초격자와 4 × 4 × 4 메쉬를 써요. mp-1265의 DFT 기준값 47.9311 W/(m K)과의 차이에는 격자 설정의 영향도 있어요.
- **전체**는 [PhononDB 구조](https://figshare.com/files/52179965)별 초격자와 메쉬, [PBE 열전도도 기준](https://figshare.com/files/68221426)을 써요. 기준 구조는 그대로 두고 변위 0.03 Å를 적용해요. 허수 진동수가 나타나거나 계산에 실패한 구조는 오류 기록에 남기고 평균에서 제외해요.

대칭 상대 차이는 `2 × (모델값 - DFT값) / (모델값 + DFT값)`으로 구해요. 양수면 모델이 더 크게 예측한 거예요. 여러 시료에서는 차이의 평균과 절댓값의 평균을 함께 보여줘요. 모드별 열전도도 오차 SRME와 공식 CPS는 계산하지 않아요.

## 분자동역학

[DynaMat v1.0](https://figshare.com/files/72655123)의 8개 시스템에서 기준 초기 구조와 온도에 맞춰 1 fs 간격으로 NVT를 실행해요. 시드는 0이고 질량중심은 고정해요. 기준과 겹치는 구간의 앞부분에서 1 ps와 공통 구간의 25% 중 더 짧은 시간을 빼요. 이후 원자 간 거리 분포, 결합각 분포, 진동 상태밀도와 압력을 비교해요. 분포 오차는 백분율로 표시해요.

**CMDS**는 8개 시스템 모두에서 압력까지 비교할 수 있을 때만 표시해요. 진동 상태밀도 30%, 결합각 20%, 압력 30%, 실행 시간 20%를 반영하므로 장비에 따라 달라져요.

예제에서 기준 파일을 받지 못하면 구리 결정의 온도만 측정해요. 모델이 압력을 지원하면 압력도 측정해요. 비교 점수는 비워 둬요. 한 스텝을 계산하는 데 걸리는 시간은 별도 옵션인 **분자동역학(MD) 계산 속도 측정**을 켜서 확인하세요.

## 이원자 분자

[Matbench Discovery의 PBE 기준 곡선](https://figshare.com/files/70956786)에서 거리와 에너지만 추려 저장했어요. 원본 92종 중 Po, At, Rn, Fr, Ra는 제외해요.

거리 6 Å의 에너지보다 5 eV 이내로 높은 첫 지점부터 6 Å까지의 기준 거리를 써요. 간격이 0.2 Å를 넘으면 분할해요. 한 변이 50 Å인 셀에서 계산한 모델 곡선과 기준 곡선에서 각각 마지막 지점의 에너지를 빼요. 공통 거리 200점에 선형 보간해 평균 절대 오차를 구하고 계산 가능한 분자별 결과를 같은 가중치로 평균해요. 단위는 분자당 eV예요.

## 데이터 출처와 해석

[Matbench Discovery](https://github.com/janosh/matbench-discovery/tree/d7c6d09395f2267aaf447d645d45e7b22e1b6508)의 [기준 데이터 목록](https://github.com/janosh/matbench-discovery/blob/d7c6d09395f2267aaf447d645d45e7b22e1b6508/matbench_discovery/data-files.yml)과 평가 코드를 참고했어요. 이원자 분자 데이터는 [원본 출처](https://github.com/janosh/matbench-discovery/blob/d7c6d09395f2267aaf447d645d45e7b22e1b6508/site/src/lib/diatomics-dft.readme.md)에 기재된 Matbench Discovery 기여자들의 자료를 축약했어요. [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)을 따라요. 외부 기준 파일은 체크섬을 대조한 뒤 재사용해요.

로컬 모델을 진단할 때 비교한 시료 수와 계산에 실패한 시료도 확인하세요.

</details>
