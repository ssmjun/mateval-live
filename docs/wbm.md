# Matbench Discovery에서 WBM 평가하기

**실험 실행 → Matbench Discovery → WBM 평가 범위**에서 물질 수를 정하세요. 처음에는 **산화물 예제** 3개로 모델과 저장 경로를 확인하세요.

| 선택 | 물질 수 | 용도 | [예상 순위](ranking.md) |
|---|---:|---|---|
| 산화물 예제 | 1~96 | 내장 산화물로 3D 경로 확인 | 표본 내 참고 순위 |
| 일부 직접 지정 | 1~256,962 | 시드 42로 중복 없이 추출하고 WBM 순서로 평가 | 표본 내 참고 순위 |
| 전체 | 256,963 | WBM 전체와 고유 원형 215,488개를 함께 채점 | 지표별 표시 |

## WBM MAE 읽기

**평가 결과**에 이번에 사용한 물질 수와 전체 WBM에서 차지하는 비율이 표시됩니다. 산화물 예제는 DFT와 모델의 안정성 판정이 다른 사례를 포함하도록 고른 표본입니다. 같은 물질 수의 무작위 표본과 결과가 다를 수 있습니다.

**50 → 30 → 20 meV/atom** 순서로 달성한 값과 다음 목표까지 줄여야 할 오차를 보여줍니다. 반올림 전 MAE로 판정합니다. 누락된 값과 이상치는 제외하고 유효한 예측 수를 표시합니다. 에너지 기준이 맞지 않으면 MAE를 채점하지 않습니다.

**20 meV/atom 이하**에서는 표시된 날짜의 공개 모델 중 MAE가 가장 낮은 점수와 비교합니다. 같은 점수면 공동 1위입니다. 비교 데이터가 없으면 순위를 추정하지 않습니다.

- **표본**은 공개 모델의 예측 중 같은 물질만 골라 다시 채점합니다.
- **전체**는 공개된 전체 WBM MAE의 자릿수에 맞춰 비교합니다. 순위표는 고유 원형의 MAE를 사용하므로 두 값이 다를 수 있습니다.

## 어떤 과제를 실행하나

MatFM Live는 [Matbench Discovery의 다섯 영역](https://github.com/janosh/matbench-discovery/blob/d7c6d09395f2267aaf447d645d45e7b22e1b6508/matbench_discovery/modeling-tasks.yml) 중 **결정 안정성과 구조 최적화**를 한 번의 구조 최적화로 평가합니다.

**전체**를 선택하면 이 두 과제에 필요한 WBM 물질을 전부 사용합니다. **평가 결과 → 세부 지표와 평가 기준**에서 실제 채점한 영역을 확인하세요.

| 공식 평가 영역 | MatFM Live 실행 범위 |
|---|---|
| 결정 안정성 예측 | 초기 구조에서 출발해 최종 에너지로 DFT 기준 hull 거리를 계산합니다. 에너지 기준이 맞는 모델에서 F1과 에너지 오차를 채점합니다. |
| 구조 최적화 | 최종 구조와 DFT 구조의 RMSD AUC를 계산합니다. 표본과 전체 실행은 대칭성도 비교합니다. |
| 포논과 열전도도 | [PhononDB-PBE 103개](https://github.com/janosh/matbench-discovery/blob/d7c6d09395f2267aaf447d645d45e7b22e1b6508/site/src/routes/benchmarks/phonons/+page.svelte)는 실행하지 않습니다. |
| 분자동역학 | [속도 측정 옵션](md.md)은 10원자 셀과 80원자 셀의 NVE 실행 시간과 물리 시간을 기록합니다. [공식 MD](https://github.com/janosh/matbench-discovery/blob/d7c6d09395f2267aaf447d645d45e7b22e1b6508/site/src/routes/benchmarks/md/+page.svelte)의 NVT 궤적 평가와 CMDS 채점은 지원하지 않습니다. |
| 이원자 분자 | [PBE와 r²SCAN 기준 곡선](https://github.com/janosh/matbench-discovery/blob/d7c6d09395f2267aaf447d645d45e7b22e1b6508/site/src/lib/diatomics-dft.readme.md)을 채점하지 않습니다. |

## 터미널에서 실행하기

[설치](first-run.md#설치) 후 아래에서 한 가지를 고르세요. 전체 예시는 GPU용 PyTorch와 CUDA 장치가 필요합니다.

```bash
# 내장 예제
python -m matfm_live run --model chgnet --wbm-scope preview --limit 3 --steps 80 --device cpu

# WBM 표본
python -m matfm_live run --model chgnet --wbm-scope sample --limit 3 --device cpu

# 전체 WBM
python -m matfm_live run --model chgnet --wbm-scope full --device cuda --headless --out runs/wbm-full
```

**일부 직접 지정**으로 평가할 때도 처음에는 WBM 데이터를 내려받습니다. 캐시는 기본적으로 `~/.cache/matfm_live/wbm`을 사용합니다. 저장 공간이 넉넉한 디스크에 `MATFM_CACHE`를 지정하고, `--out`에는 새 실행 폴더를 지정하세요. 구조를 순서대로 계산하므로 전체 실행에는 오랜 시간이 걸립니다.

## DFT 기준과 모델 예측 비교

WBM은 알려진 결정 구조에서 원소를 치환해 만든 후보 구조를 제공합니다. **최적화 경로**에서 3D 화면을 **DFT 구조**로 전환하면 DFT 최적화 결과가 보입니다. 그래프는 계속 모델의 경로를 보여 줍니다.

| 화면에 표시된 결과 | 확인할 내용 |
|---|---|
| 최종 힘 수렴 | 마지막 평가의 최대 힘이 해당 실행의 기준을 충족했는지 확인합니다. 산화물 예제는 중간에 힘 기준을 충족해도 지정한 횟수까지 진행합니다. |
| 구조 점수 | DFT 최적화 구조와 모델의 최종 구조가 얼마나 가까운지 봅니다. 물질별 점수를 평균한 지표가 RMSD AUC입니다. |
| 안정성 판정 | 같은 DFT 기준면에서 DFT와 모델 각각의 ΔE를 계산합니다. ΔE ≤ 0이면 안정, ΔE > 0이면 불안정으로 분류합니다. |

**물질별 분석 → WBM 안정성 판정 비교**에서 **판정 일치** 또는 **판정 불일치**를 누르세요. [산화물 예제](example.md)에서 최종 힘 기준을 충족한 85개 중 2개는 DFT와 모델의 판정이 달랐습니다.

| DFT 판정 | 모델 안정 | 모델 불안정 |
|---|---|---|
| 안정 | 판정 일치 (TP) | 판정 불일치 (FN) |
| 불안정 | 판정 불일치 (FP) | 판정 일치 (TN) |

화면의 네 유형에는 직접 예측한 물질만 들어갑니다. **계산 실패**, **이상치 제외**, **안정성 미평가**는 별도로 표시합니다.

표본과 전체를 채점할 때는 누락된 값과 이상치를 불안정 예측으로 처리합니다. 그래서 공식 방식으로 집계한 FN과 TN은 화면의 직접 예측 건수보다 클 수 있습니다.

**3D 경로**는 96개 이하에서 모든 물질, 97개 이상에서 처음 3개 물질만 저장합니다. 나머지 물질도 최종 결과를 기록합니다.

실행 폴더의 `wbm-geo-opt.jsonl.gz`에는 유효한 최종 구조, `wbm-discovery.csv.gz`에는 에너지 기준이 확인된 실행의 물질별 형성 에너지(eV/atom)가 들어갑니다.

## 표본과 전체의 채점 기준

[Matbench Discovery v1.4.0의 실행 절차][run]와 [채점 규칙][score]을 로컬에서 구현했습니다.

- **최적화**는 ASE FIRE로 원자와 셀을 최대 500스텝 완화합니다. 초기 상태를 포함해 최대 501회 평가합니다. 기본은 FrechetCellFilter와 최대 일반화 힘 0.05 eV/Å 미만입니다. MatterSim 5M은 ExpCellFilter와 0.02 eV/Å 미만을 씁니다. 수렴하면 일찍 멈추고, 최대 스텝까지 미수렴해도 유효한 최종값은 채점합니다.
- **안정성**은 고정된 DFT 기준면을 사용합니다. MP 원소 기준 에너지를 소수점 4자리로 반올림해 형성 에너지를 계산합니다. `예측 hull 거리 = DFT hull 거리 + 예측 형성 에너지 − DFT 형성 에너지`를 1 µeV/atom 단위로 계산하고, 0 이하를 안정으로 판정합니다.
- **에너지 오차**는 DFT 형성 에너지와 5 eV/atom 초과 차이 나는 예측을 이상치로 처리합니다. 누락된 값과 이상치는 MAE, RMSE, R²에서 제외합니다. 화면은 meV/atom, `scores.json`의 `discovery` 항목은 eV/atom입니다.
- **[구조 점수][geo]**는 `StructureMatcher(stol=1.0, scale=False)`의 정규화 RMSD를 사용합니다. RMSD AUC는 물질별 `max(1 − RMSD/0.05, 0)`의 평균입니다. 매칭 실패와 누락은 0점이며, 매칭이 전혀 없으면 점수를 비웁니다. 대칭성은 허용 오차 0.01 Å와 0.00001 Å에서 집계합니다.

### 내 모델 연결

[계산기 등록](studio.md#고정-모델-등록) 시 `make_calculator()`는 총에너지(eV), 힘(eV/Å), 응력(eV/Å³)을 제공하는 ASE 계산기를 반환합니다. 모델이 사용하는 에너지 기준에 맞춰 아래 형식 중 하나를 고르세요.

| 반환값 | 채점 방식 |
|---|---|
| `return calc, "mp2020"` | 이미 MP2020 보정된 총에너지를 사용합니다. CHGNet 0.3.0이 해당합니다. |
| `return calc, "mp_raw"` | 표본과 전체에서 예측 에너지와 최종 구조에 MP2020 보정을 적용합니다. MACE-MPA-0과 MatterSim 5M이 해당합니다. |
| `return calc` | 에너지 기준을 검증하기 전에는 구조와 수렴 결과만 채점합니다. |

## 데이터 출처와 공유

- Janosh Riebesell, [Matbench Discovery – Data Files](https://doi.org/10.6084/m9.figshare.22715158.v42), Figshare. 구조, 정답과 이를 포함한 로그를 공유할 때 출처와 [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)을 유지하고 가공 내용을 표시하세요.
- [공식 데이터 목록][data]의 초기 구조, DFT 구조, MP 원소 기준, 2026년 11월 19일 WBM 정답을 사용합니다. 원본에 접속할 수 없거나 대체 파일이 캐시에 있으면 [검증된 대체 자료](../matfm_live/wbm_data.py)를 사용합니다. 초기 구조는 JSONL에서도 읽으며, [공식 parity 자료][parity]의 형성 에너지와 hull 거리를 2023년 자료의 ID, 조성, 고유 원형 정보에 연결합니다. 해시 검증에 실패하면 평가를 중단합니다.
- [산화물 예제](example.md)는 원자 6~14개와 산소 6배위 환경을 가진 96개 물질만 추렸습니다. 순서, 좌표 표기, 파일 형식을 바꾸고 원소별 에너지와 hull 기준을 추가했습니다. 처음 3개는 결과를 확인한 후 고른 사례입니다. 예제는 초기 평가를 포함해 지정 횟수를 모두 수행합니다. [CHGNet](https://doi.org/10.1038/s42256-023-00716-3) 0.3.0의 96개 × 80회 기록은 F1 0.8000, MAE 32.528 meV/atom, RMSD AUC 0.60068입니다. 이 값으로 전체 순위를 추정할 수 없습니다.
- 논문 [Matbench Discovery](https://doi.org/10.1038/s42256-025-01055-1), [WBM](https://doi.org/10.1038/s41524-020-00481-6), [Materials Project](https://doi.org/10.1063/1.4812323)

[run]: https://github.com/janosh/matbench-discovery/blob/d7c6d09395f2267aaf447d645d45e7b22e1b6508/matbench_discovery/discovery.py
[score]: https://github.com/janosh/matbench-discovery/blob/d7c6d09395f2267aaf447d645d45e7b22e1b6508/matbench_discovery/metrics/discovery.py
[geo]: https://github.com/janosh/matbench-discovery/blob/d7c6d09395f2267aaf447d645d45e7b22e1b6508/matbench_discovery/metrics/geo_opt.py
[data]: https://github.com/janosh/matbench-discovery/blob/d7c6d09395f2267aaf447d645d45e7b22e1b6508/matbench_discovery/data-files.yml
[parity]: https://github.com/janosh/matbench-discovery/blob/d7c6d09395f2267aaf447d645d45e7b22e1b6508/site/src/lib/parity/energy-parity-manifest.json
