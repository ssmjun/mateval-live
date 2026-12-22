# CHGNet은 어떤 물질의 안정성을 잘못 예측했을까?

![MAE 32.5280 meV/atom과 다음 목표를 확인하고, 오판한 산화물의 3D 구조를 분석하는 29초 영상](media/results-mae-851071a77c.webp)

**[설치 없이 써 보기 (ZIP)](https://github.com/ssmjun/matfm-live/raw/refs/heads/main/docs/media/MatFM-Live-Preview.zip)**

압축을 풀고 `MatFM-Live-Preview.html`을 열면 영상 속 96개 물질의 3D 구조와 모델 순위를 확인할 수 있습니다.

## 평가 결과

CHGNet 0.3.0은 산화물 96개 중 **92개의 안정성을 맞혔습니다.**

- 실제로 안정한 10개 중 8개를 찾았습니다. 재현율은 80%입니다.
- 안정하다고 예측한 10개 중 8개가 실제로 안정했습니다. 정밀도도 80%입니다.

![CHGNet으로 산화물 96개를 평가한 결과. WBM 전체의 0.0374%를 평가했고 MAE는 32.5280 meV/atom입니다.](media/wbm-results.png)

같은 산화물 96개로 공개 모델 57개와 비교하면 **F1은 0.8000으로 54위, MAE는 32.5280 meV/atom으로 52위**입니다.

공식 고유 원형 점수표에 이 F1을 그대로 대입하면 42위입니다. [평가한 물질이 다르므로](ranking.md#일부-물질만-평가했을-때) WBM 전체 순위로 해석할 수 없습니다.

MAE를 **2.5280 meV/atom** 더 낮추면 다음 목표인 30 meV/atom에 도달합니다.

**순위표 보기 → MAE → 내 MAE 순위**를 누르세요. 강조된 행에서 지표별 점수와 순위를 함께 읽을 수 있습니다. 좁은 화면에서는 오른쪽 목록에서 지표를 바꾸세요.

![같은 산화물로 비교한 58개 결과 중 MAE 32.5280 meV/atom으로 52위인 CHGNet 실행](media/wbm-rank.png)

## 물질별 분석

**틀린 물질**에서 **불안정한데 안정으로 예측**을 고르세요. 두 물질 중 절대 오차가 더 큰 **Yb₂CrSbO₆**를 누르면 구조가 열립니다. **물질별 분석으로 돌아가기**를 누르면 같은 두 물질이 다시 보여요.

![불안정한 물질을 안정으로 잘못 예측한 두 사례. Yb₂CrSbO₆와 Sr₂CoPtO₆](media/wbm-materials.png)

## 판정이 바뀐 지점

**CHGNet은 Yb₂CrSbO₆를 안정으로 판정했지만, DFT 정답은 불안정이었습니다.** 최적화 도중 판정이 바뀌었고, 80회째에도 힘이 수렴하지 않았습니다.

![Yb₂CrSbO₆의 구조 최적화 80회와 에너지 변화. 71회에 안정성 예측이 바뀝니다.](media/relaxation.webp)

**물질별 분석**에서 `wbm-4-26499`를 검색해 물질을 열고 **최적화 경로 → Hull 대비**를 선택하세요. Hull 대비 에너지가 0 이하이면 안정입니다.

| 평가 시점 | Hull 대비 에너지 (meV/atom) | 판정 |
|---|---:|---|
| 70회 | +3.79 | 불안정 |
| **71회** | **−9.63** | **안정으로 전환** |
| 최종 80회 | −67.26 | 안정 |
| DFT 기준 | +19.68 | 불안정 |

최종 절대 오차는 **86.94 meV/atom**입니다. 최대 일반화 힘은 **0.202 eV/Å**로 수렴 기준인 0.05 eV/Å보다 컸습니다. 오판과 미수렴이 함께 나타났으므로 평가 횟수를 늘려 최종 값이 달라지는지 확인할 만합니다.

## 강철 항복 강도

[첫 실험](first-run.md)에서는 같은 CHGNet 0.3.0 체크포인트로 Matbench의 강철 312개 시료도 평가했습니다. 고정한 원소 임베딩에서 출발해 각 훈련 폴드마다 선형 예측기를 학습했습니다. **MAE가 낮을수록** 실측값에 가깝습니다.

| 폴드 1 | 폴드 2 | 폴드 3 | 폴드 4 | 폴드 5 | 평균 ± 표준편차 |
|---:|---:|---:|---:|---:|---:|
| 181.89 | 154.09 | 142.71 | 155.51 | 148.15 | **156.47 ± 13.50 MPa** |

**물질별 분석 → 큰 회귀 오차**를 누르면 이 실험에서 절대 오차가 가장 컸던 상위 5% 시료 16건을 확인할 수 있습니다.

<details>
<summary>영상과 소규모 예제 내려받기</summary>

- [결과 분석 영상 (29초, 1440p MP4)](https://github.com/ssmjun/matfm-live/raw/refs/heads/main/docs/media/MatFM-Results.mp4?v=c421ffecde)
- [산화물 3개 리포트 (ZIP)](https://github.com/ssmjun/matfm-live/raw/refs/heads/main/docs/media/MatFM-Example.zip)

</details>

이 예제는 CPU에서 실행했습니다. 오판 사례를 살펴보려고 고른 표본이므로 WBM 전체의 정확도를 추정하기 어렵습니다.

[Janosh Riebesell의 Matbench Discovery 데이터](https://doi.org/10.6084/m9.figshare.22715158.v42)를 [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)에 따라 가공했습니다. [WBM 데이터 출처와 변경 내역](wbm.md#데이터-출처와-공유)을 확인하세요.
