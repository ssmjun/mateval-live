# Matbench Discovery에서 WBM 평가하기

**실험 실행**에서 **Matbench Discovery**를 켜세요. 처음에는 **산화물 예제**의 **물질 수**를 **3개**로 줄인 뒤 **평가 시작**을 누르세요.

| WBM 평가 범위 | 물질 수 | 용도 | 순위 |
|---|---:|---|---|
| 산화물 예제 | 1~96 | 내장 산화물로 3D 경로 확인 | 표본 순위 |
| 일부 직접 지정 | 1~256,962 | 시드 42로 중복 없이 추출하고 WBM 순서로 평가 | 표본 순위 |
| 전체 | 256,963 | WBM 전체와 고유 원형 215,488개를 함께 채점 | 지표별 표시 |

## WBM MAE 읽기

**평가 결과 → Matbench Discovery**에서 물질 수와 전체 WBM 대비 비율을 확인하세요. **WBM MAE**는 모델 예측과 DFT 기준값의 평균 절대 오차예요. 낮을수록 좋아요.

- 기본 목표는 **50 → 30 → 20 meV/atom**이에요. 반올림 전 MAE로 달성 여부와 다음 목표까지 남은 차이를 계산해요. **평가 결과 → 결과 분석 → 목표 설정**에서 MAE를 입력하고 **저장**하면 그 목표만 적용해요.
- 누락과 이상치는 빼고 유효한 예측 수를 표시해요. 에너지 기준이 맞지 않으면 MAE를 계산하지 않아요.
- 산화물 예제에는 DFT와 모델의 안정성 판정이 다른 사례를 골라 넣었어요. 같은 수의 무작위 표본과 결과가 다를 수 있어요.

<details>
<summary>기본 목표 20 meV/atom을 달성하면 누구와 비교하나요?</summary>

표시된 날짜에 공개된 모델 중 MAE가 가장 낮은 모델과 비교해요. 동점은 공동 1위이고 비교 자료가 없으면 순위를 추정하지 않아요.

- **표본**은 공개 모델의 예측에서 같은 물질만 골라 다시 채점해요.
- **전체**는 공개된 전체 WBM MAE의 자릿수에 맞춰 비교해요. 순위표의 MAE는 고유 원형 기준이라 값이 다를 수 있어요.

</details>

## 어떤 과제를 실행하나

**Discovery 과제 선택**에서 <strong>WBM만 (기본 2개)</strong>를 고르면 **결정 안정성**과 **구조 최적화**를 평가해요. 모델이 최적화한 구조를 DFT와 비교하고 힘 수렴 여부를 따로 표시해요. 에너지 기준이 맞으면 안정성 판정과 에너지 오차도 보여줘요.

5개 과제를 모두 소규모로 실행하려면 <strong>전체 과제 (5개)</strong>와 **산화물 예제**를 함께 고르세요. **일부 직접 지정**은 WBM 물질 수만 줄여요.

**분자동역학(MD) 계산 속도 측정**을 켜면 원자의 움직임을 한 스텝 계산하는 데 걸리는 시간을 재요. 원자 10개가 든 Yb₂CrSbO₆ 기본 셀과 이를 2×2×2로 반복한 80원자 셀을 비교해요.

## 터미널에서 실행하기

설치한 환경에서 명령 하나를 고르세요. 전체 평가 예시에는 GPU용 PyTorch와 CUDA 장치가 필요해요.

```bash
# 내장 예제
python -m matfm_live run --model chgnet --wbm-scope preview --limit 3 --steps 80 --device cpu

# WBM 표본
python -m matfm_live run --model chgnet --wbm-scope sample --limit 3 --device cpu

# 전체 WBM
python -m matfm_live run --model chgnet --wbm-scope full --device cuda --headless --out runs/wbm-full
```

**일부 직접 지정**을 선택해도 처음에는 WBM 데이터를 내려받아요. 기본 캐시는 `~/.cache/matfm_live/wbm`이에요. 공간이 넉넉한 디스크에 `MATFM_CACHE`를 지정하고, `--out`에는 새 실행 폴더를 지정하세요. 구조를 순서대로 계산해 전체 평가는 오래 걸려요.

## DFT 기준과 모델 예측 비교

**평가 결과 → Matbench Discovery → 구조 보기**에서 물질을 선택하세요. **DFT 구조**를 누르면 3D 화면에 DFT 최적화 결과가 나와요. 그래프에는 모델의 최적화 경로가 그대로 남아요.

| 항목 | 읽는 법 |
|---|---|
| 최종 힘 수렴 | 마지막 최대 힘이 기준을 충족했는지 봐요. 산화물 예제는 중간에 수렴해도 지정한 횟수까지 실행해요. |
| 구조 점수 | 모델의 최종 구조가 DFT 최적화 구조에 얼마나 가까운지 보여줘요. 물질별 평균이 RMSD AUC예요. |
| 안정성 판정 | 같은 DFT 기준면에서 모델과 DFT의 ΔE를 각각 구해요. ΔE ≤ 0이면 안정, ΔE > 0이면 불안정이에요. |

**물질별 분석 → WBM 안정성 판정 비교**에서 **판정 일치**나 **판정 불일치**를 누르세요. 산화물 96개 예제에서는 힘이 수렴한 85개 중 2개의 판정이 달랐어요.

| DFT 판단 | 모델 판단: 안정 | 모델 판단: 불안정 |
|---|---|---|
| 안정 | 판정 일치 (TP) | 판정 불일치 (FN) |
| 불안정 | 판정 불일치 (FP) | 판정 일치 (TN) |

표에는 직접 예측한 물질만 들어가요. **계산 실패**, **이상치 제외**, **안정성 미평가**는 따로 표시해요. 표본·전체 채점에서는 누락과 이상치를 불안정 예측으로 처리해 공식 FN과 TN이 화면보다 클 수 있어요.

**3D 경로**는 96개 이하면 모두, 97개 이상이면 처음 3개만 저장해요. 나머지도 최종 결과는 기록해요.

- `wbm-geo-opt.jsonl.gz`에 유효한 최종 구조를 저장해요.
- `wbm-discovery.csv.gz`에는 에너지 기준이 확인된 실행의 물질별 형성 에너지(eV/atom)를 저장해요.

## 표본과 전체의 채점 기준

WBM 후보는 알려진 결정 구조의 원소를 치환해 만들어요. Matbench Discovery v1.4.0의 절차와 채점 규칙을 사용해요.

<details>
<summary>최적화 조건과 안정성·에너지·구조 점수 계산법</summary>

공식 [실행 절차][run]와 [채점 규칙][score]을 로컬에서 구현했어요.

- **최적화**는 ASE FIRE로 원자와 셀을 최대 500스텝 완화해요. 초기 상태를 포함해 최대 501회 평가해요. 기본은 FrechetCellFilter와 최대 일반화 힘 0.05 eV/Å 미만이에요. MatterSim 5M은 ExpCellFilter와 0.02 eV/Å 미만을 써요. 수렴하면 멈추고, 최대 스텝까지 미수렴해도 유효한 최종값은 채점해요.
- **안정성**은 고정된 DFT 기준면을 써요. MP 원소 기준 에너지를 소수점 4자리로 반올림해 형성 에너지를 구해요. `예측 hull 거리 = DFT hull 거리 + 예측 형성 에너지 − DFT 형성 에너지`를 1 µeV/atom 단위로 계산해 0 이하면 안정으로 판정해요.
- **에너지 오차**는 DFT 형성 에너지와 비교해요. 차이가 5 eV/atom을 넘으면 이상치로 처리해요. 누락과 이상치는 MAE, RMSE, R²에서 제외해요. 화면 단위는 meV/atom, `scores.json`의 `discovery` 항목은 eV/atom이에요.
- [**구조 점수**][geo]는 `StructureMatcher(stol=1.0, scale=False)`의 정규화 RMSD를 써요. RMSD AUC는 물질별 `max(1 − RMSD/0.05, 0)`의 평균이에요. 매칭 실패와 누락은 0점이며 한 건도 매칭되지 않으면 점수를 비워 둬요. 대칭성은 허용 오차 0.01 Å와 0.00001 Å에서 집계해요.

</details>

### 내 모델 연결

[계산기 등록](studio.md#고정-모델-등록) 시 `make_calculator()`가 총에너지(eV), 힘(eV/Å), 응력(eV/Å³)을 제공하는 ASE 계산기를 반환하도록 하세요. 에너지 기준에 맞춰 반환값을 고르세요.

| 반환값 | 채점 방식 |
|---|---|
| `return calc, "mp2020"` | CHGNet 0.3.0처럼 이미 MP2020 보정된 총에너지를 써요. |
| `return calc, "mp_raw"` | 표본과 전체에서 예측 에너지와 최종 구조에 MP2020 보정을 적용해요. MACE-MPA-0과 MatterSim 5M이 해당해요. |
| `return calc` | 에너지 기준을 검증하기 전에는 구조와 수렴 결과만 채점해요. |

## 데이터 출처와 공유

Janosh Riebesell, [Matbench Discovery – Data Files](https://doi.org/10.6084/m9.figshare.22715158.v42), Figshare. 구조, 정답과 이를 포함한 로그를 공유할 때 출처와 [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)을 유지하고 가공 내용을 표시하세요.

<details>
<summary>원자료, 산화물 예제 구성과 관련 논문</summary>

- [공식 데이터 목록][data]의 초기 구조, DFT 구조, MP 원소 기준, 2026년 11월 19일 WBM 정답을 써요. 원본에 접속할 수 없거나 대체 파일이 캐시에 있으면 [검증된 대체 자료](../matfm_live/wbm_data.py)를 써요. 초기 구조는 JSONL에서도 읽고 [공식 parity 자료][parity]의 형성 에너지와 hull 거리를 2023년 자료의 ID, 조성, 고유 원형 정보에 연결해요. 해시 검증에 실패하면 평가를 중단해요.
- [산화물 예제](example.md)는 원자 6~14개와 산소 6배위 환경을 가진 96개 물질을 추렸어요. 순서, 좌표 표기, 파일 형식을 바꾸고 원소별 에너지와 hull 기준을 추가했어요. 처음 3개는 결과를 확인한 뒤 고른 사례예요. [CHGNet](https://doi.org/10.1038/s42256-023-00716-3) 0.3.0의 96개 × 80회(초기 평가 포함) 기록은 F1 0.8000, MAE 32.528 meV/atom, RMSD AUC 0.60068이에요. 이 값으로 전체 순위를 추정할 수 없어요.
- 논문 [Matbench Discovery](https://doi.org/10.1038/s42256-025-01055-1), [WBM](https://doi.org/10.1038/s41524-020-00481-6), [Materials Project](https://doi.org/10.1063/1.4812323)

</details>

[run]: https://github.com/janosh/matbench-discovery/blob/d7c6d09395f2267aaf447d645d45e7b22e1b6508/matbench_discovery/discovery.py
[score]: https://github.com/janosh/matbench-discovery/blob/d7c6d09395f2267aaf447d645d45e7b22e1b6508/matbench_discovery/metrics/discovery.py
[geo]: https://github.com/janosh/matbench-discovery/blob/d7c6d09395f2267aaf447d645d45e7b22e1b6508/matbench_discovery/metrics/geo_opt.py
[data]: https://github.com/janosh/matbench-discovery/blob/d7c6d09395f2267aaf447d645d45e7b22e1b6508/matbench_discovery/data-files.yml
[parity]: https://github.com/janosh/matbench-discovery/blob/d7c6d09395f2267aaf447d645d45e7b22e1b6508/site/src/lib/parity/energy-parity-manifest.json
