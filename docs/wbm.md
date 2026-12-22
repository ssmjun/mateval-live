# Matbench Discovery · WBM 산화물 미리보기

```bash
python -m matfm_live run --model chgnet --limit 3 --steps 80 --device cpu
```

`--limit`은 1~96 사이에서 선택한다. 처음 세 물질은 분류가 뒤집힌 사례와 안정·불안정 정답 사례를 나란히 볼 수 있도록 결과를 확인한 뒤 골랐다. 이 수치로 전체 WBM 성능이나 순위를 추정할 수 없다. 96개 전체도 6~14개 원자와 산소 6배위 환경을 가진 산화물로 한정했다. 64개는 Mn, Cr, Fe, Co, V 중 하나가 중심 원소이고, 나머지 32개는 이 다섯 원소가 없다.

| 사례 | WBM ID | DFT 기준선 대비 정답 | CHGNet 80회 예측 |
|---|---|---:|---:|
| Yb₂CrSbO₆ | wbm-4-26499 | +19.68 | −67.26 |
| MnSbO₄ | wbm-1-40871 | −16.68 | −5.99 |
| Sr₂TmAlO₆ | wbm-4-25951 | +108.86 | +124.86 |

표의 단위는 meV/atom이며 0 이하면 안정으로 분류한다. Yb₂CrSbO₆는 이번 CPU 실행에서 68회에 +16.94, 71회에 −9.63으로 바뀌었다. 80회에는 최대 일반화 힘이 0.202 eV/Å로 수렴 기준보다 높았다. 실행 환경에 따라 경로는 달라질 수 있다.

## 산화물 96개 실행 기록

CHGNet 0.3.0으로 구조당 초기 평가 포함 80회, 총 7,680회 평가했다. 구조 매칭은 94/96개, 최종 힘 기준 수렴은 85/96개, 정규화 RMSD AUC는 0.60068이었다. 안정성 F1은 0.8000(TP 8, FP 2, FN 2, TN 84), 에너지 MAE는 32.528 meV/atom이었다. 이 저장 기록은 CPU 작업자 4개로 병렬 실행해 총 389.15초가 걸렸다. Studio의 기본 실행기는 구조를 순서대로 처리하므로 소요 시간에 차이가 있다.

## 내 모델 연결

`my_model.py`를 실행 위치에 두고 `python -m matfm_live run --model my_model`을 실행한다. 아래 예제에서 계산기 생성 줄을 자신의 체크포인트 로더로 교체한다. 임의의 함수도 `--model my_model:make_calculator --suite discovery` 형식으로 선택할 수 있다. 사용자 정의 모델의 장치 선택은 함수 안에서 처리한다.

```python
def make_calculator():
    from chgnet.model.dynamics import CHGNetCalculator

    calc = CHGNetCalculator(use_device="cpu")
    return calc, "mp2020"
```

- ASE 계산기는 한 번의 `calculate()` 요청으로 셀 전체 에너지(eV), 원자별 힘(eV/Å), 응력(eV/Å³)을 `results`에 저장해야 한다. 계산기 한 개를 여러 물질에 재사용한다. 주기경계 조건에서 원자와 셀을 함께 완화한다.
- `return calc, "mp2020"`은 **MP2020 보정이 이미 반영된 총에너지**를 출력할 때만 사용한다. CHGNet 0.3.0이 이 경우에 해당한다. 별도 보정을 추가하지 않는다.
- 에너지 기준이 다르거나 검증 전이면 `return calc`만 사용한다. 이 경우에도 원자 이동, 에너지, 힘, 구조 점수를 기록한다. 안정성 예측, F1, 형성 에너지 오차는 비워 둔다. 예컨대 OMat 기반 모델은 별도 기준 에너지와 보정 검증이 필요하다.

## 평가와 기록

1. ASE FIRE와 FrechetCellFilter로 최적화한다. 초기 구조 평가도 횟수에 포함하고 조기 종료 없이 지정한 횟수를 채운다. 모든 프레임은 실제 계산 좌표(Å)와 격자 벡터(행 기준)를 보존한다. 각 평가의 결과를 ASE SinglePointCalculator로 고정해 필터와 최적화 단계에서 재사용한다.
2. `fmax`는 셀 자유도를 포함한 최대 일반화 힘이다. 마지막 평가에서 0.05 eV/Å 이하를 수렴으로 센다. 에너지 필드는 eV/atom 단위다. 원본 DFT 구조의 원자 순서와 격자 기준은 모델 구조와 다를 수 있다.
3. 마지막 구조를 DFT 구조와 pymatgen StructureMatcher(stol=1.0, scale=False)로 비교한다. 정규화 RMSD를 d라 할 때 물질별 점수는 max(1 − d/0.05, 0)이고 매칭 실패는 0이다. 평균이 RMSD AUC다.
4. MP2020 기준이면 원자당 예측 에너지에서 조성 가중 원소 기준 에너지를 차감한다. 이 형성 에너지에서 고정된 DFT hull 기준값을 빼고 1,000을 곱한 값이 `hull`이다. 기준값은 DFT 형성 에너지에서 DFT hull 대비 에너지를 뺀 값이다. 모델과 최적화기는 정답을 입력받지 않는다.
5. 최종 예측과 정답의 절대 차이를 평균하여 MAE(meV/atom)를 구한다. F1은 2TP / (2TP + FP + FN)으로 계산하며 분모가 0이면 비워 둔다. 이 미리보기에는 열전도도, 포논, MD 및 공식 제출 검증이 포함되지 않는다.

## 데이터 출처와 공유

이 미리보기의 구조·정답 및 이를 담은 로그에는 아래 출처와 [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) 표시를 유지한다. 원자료를 96개로 줄이고 순서, 좌표 표기, 파일 구조를 변경했다. 조성별 원소 기준 에너지와 고정 hull 기준값을 계산해 추가했다.

- Janosh Riebesell, [Matbench Discovery – Data Files](https://doi.org/10.6084/m9.figshare.22715158.v42), Figshare. [초기 구조](https://figshare.com/files/53161835), [DFT 구조](https://figshare.com/files/53161832), [Materials Project 원소 기준](https://figshare.com/files/40387775).
- J. Riebesell 외, [Matbench Discovery](https://doi.org/10.1038/s42256-025-01055-1). 형성 에너지와 안정성은 [공식 2026년 11월 parity 자료](https://github.com/janosh/matbench-discovery/releases/download/v1.0.0/energy-parity-wbm-v1-base-c48f19a98b126553.json.gz)의 소수점 아래 6자리 값을 사용했다.
- H.-C. Wang, S. Botti, M. A. L. Marques, [WBM](https://doi.org/10.1038/s41524-020-00481-6). A. Jain 외, [Materials Project](https://doi.org/10.1063/1.4812323).
- 기본 모델은 [CHGNet](https://doi.org/10.1038/s42256-023-00716-3) 0.3.0이다. 저장소에 체크포인트를 포함하지 않는다.
