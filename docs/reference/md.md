# MD 한 스텝에 걸리는 시간 측정

분자동역학(MD)은 원자에 작용하는 힘을 바탕으로 원자의 움직임을 한 단계씩 계산해요. 여기서는 컴퓨터가 한 단계(스텝)를 계산하는 데 실제로 몇 초가 걸리는지 재요.

**10개와 80개는 시뮬레이션에 쓰는 원자 수**예요. Yb₂CrSbO₆의 기본 셀에는 원자가 10개 있어요. 이 셀을 세 방향으로 두 번씩 반복하면 원자가 80개(10 × 2 × 2 × 2)인 셀이 돼요. 두 셀의 계산 속도는 Matbench Discovery 공식 점수에 포함되지 않아요.

## 실행

1. **실험 실행 → 평가 범위**에서 **Matbench Discovery**를 켜세요. WBM 계산을 최소화하려면 **물질 수**에 1을 입력하세요.
2. **분자동역학(MD) 계산 속도 측정**을 켜세요. 처음에는 **셀별 MD 스텝**을 60, **시간 간격 Δt**를 1 fs로 두고 **평가 시작**을 누르세요.
3. **평가 결과 → 실행 시간 → MD 시간 계산기**에서 셀 크기를 바꿔 보세요.

**Δt**는 한 스텝 동안 시뮬레이션에서 흐르는 시간이에요. Δt가 1 fs라면 1,000스텝이 1 ps예요. 실제로 계산에 걸리는 시간은 **평균 초/step**에 1,000을 곱해 추정해요.

<details>
<summary>터미널에서 MD 속도만 측정하기</summary>

Python 3.12 가상환경에서 `python -m pip install -e ".[chgnet]"`을 실행하세요. 아래 명령은 Linux 또는 macOS에서 예제와 같은 조건으로 측정해요.

```bash
OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 \
python -m matfm_live.md_speed --model chgnet --device cpu \
  --warmup 10 --steps 60 --dt-fs 1 --temperature-K 300 --seed 42 \
  --out md-timing.json
```

- CLI 기본값은 예열 8스텝과 측정 50스텝이에요. `--small-only`는 10원자 셀만 측정해요. 결과는 새 파일에 저장하세요.
- 내 모델은 `--model my_model`로 `make_calculator()`를 호출하거나 `--model my_model:factory`로 함수를 지정하세요. 신뢰하는 모듈만 사용하세요. ASE 계산기 또는 `(계산기, 에너지 기준)`을 반환하면 돼요. 속도 측정에는 에너지 기준 변환이 없어요.
- 사용자 계산기의 장치와 스레드는 직접 설정하세요. GPU에서는 실제 장치를 지정해야 PyTorch CUDA 또는 MPS와 동기화할 수 있어요.

```bash
python -m matfm_live report runs/trial/discovery.jsonl --md-timing md-timing.json -o timings.html
```

로그 경로를 실제 기록에 맞게 바꾸고, 첨부하는 속도 측정 파일의 모델과 장치를 확인하세요.

</details>

## 예제 실행 결과

CHGNet 0.3.0으로 셀마다 10스텝을 예열한 뒤 60스텝을 측정했어요. **1 ps와 10 ps는 60스텝에서 추정한 값**이에요.

| 원자 수 | 중앙값 (초/스텝) | 평균 | 90백분위 | 스텝/초 | 1 ps 추정 | 10 ps 추정 |
|---:|---:|---:|---:|---:|---:|---:|
| 10 | 0.134 | 0.141 | 0.151 | 7.092 | 2분 21초 | 23분 30초 |
| 80 | 1.151 | 1.229 | 1.611 | 0.813 | 20분 29초 | 3시간 24분 53초 |

<details>
<summary>실행 환경과 측정에서 제외한 시간</summary>

공유 Intel Xeon Platinum 8573C CPU, PyTorch 2.13.0+cpu 한 스레드, chgnet 0.4.2, ASE 3.30.0을 사용했어요. 셀마다 초기 힘 1회와 적분 70회를 합쳐 힘을 총 71회 요청했어요.

모델 생성 8.69초, 초기 힘 계산 0.97초와 7.58초, 준비 적분 1.67초와 14.22초는 표에서 제외했어요. 10원자와 80원자의 마지막 온도는 각각 약 513 K와 441 K였어요. DFT 구조에서 출발한 짧은 NVE 궤적이므로 300 K 평형 상태의 물성이나 장기 안정성에 관한 결론은 낼 수 없어요.

</details>

## 1,000스텝 별도 검증

10원자 셀을 같은 조건에서 10스텝 예열한 뒤 1,000스텝을 직접 재니 **141.94초**가 걸렸어요. 위 추정치 141.00초보다 0.94초 길었어요. 80원자 셀은 60스텝만 측정했어요.

<details>
<summary>10원자 셀에서 1,000스텝을 측정하고 리포트에 추가하기</summary>

```bash
python -m matfm_live.md_speed --small-only --steps 1000 --warmup 10 --dt-fs 1 --out md-check.json
python -m matfm_live report runs/trial/discovery.jsonl --md-timing md-timing.json --md-check md-check.json -o check.html
```

</details>

## 무엇을 측정하는가

`matfm_live.md_speed`는 ASE의 **Velocity Verlet** 적분기로 원자의 위치와 운동량을 갱신해요. 모델 로드, 첫 힘 계산, 예열과 파일 저장 시간은 제외해요. 짧은 측정만으로 장시간 에너지 보존이나 복잡한 용매계의 속도를 판단하기는 어려워요.

<details>
<summary>초기 구조와 온도, 힘 요청 수, 시간 계산법</summary>

- **구조**는 [WBM](../wbm.md)의 `wbm-4-26499` Yb₂CrSbO₆ DFT 최종 구조로 시작해요. Discovery 예측에서는 WBM 초기 구조를 써요. 10원자 셀과 세 축을 두 배씩 늘린 80원자 셀 모두 주기경계와 고정 셀을 사용해요.
- **온도**는 Maxwell–Boltzmann 분포로 속도를 생성하고 중심 운동량을 제거한 뒤 ASE 기준으로 초기 300 K에 맞춰요. 이후 NVE라 온도가 변할 수 있어요. 예열만으로 열평형을 확인할 수는 없어요.
- **힘**은 처음 한 번 계산해요. 매 스텝 이전 힘을 재사용해 위치를 바꾸고 새 힘을 한 번 요청한 뒤 운동량을 갱신해요. 앙상블이나 내부 반복을 사용하면 ASE 계산기에 요청한 횟수와 실제로 신경망을 호출한 횟수가 다를 수 있어요.
- **실측 시간** `times_s`는 스텝마다 적분, 이웃 구성, 새 힘 계산에 걸린 시간이에요. 화면 갱신은 제외해요. `model_load_s`는 import와 모델 초기화에 걸린 시간이에요. 같은 계산기로 두 셀을 차례로 측정해요.
- **시간 환산**에서 스텝/초는 측정 스텝 수를 총 측정 시간으로 나눈 값이에요. 90백분위는 정렬한 관측 시간을 선형 보간해요. 1 ps의 소요 시간은 `ceil(1000 / dt_fs) × mean_s`로 추정해요.
- **장치 비교**는 같은 입력으로 여러 번 반복하세요. 다른 프로세스, 이웃 수, 원소 조성, 모델 정밀도, 장치와 입출력 비용에 따라 달라져요. 프로세스 CPU 시간(`measured_process_cpu_s`)과 실제 경과 시간(`measured_wall_s`)의 차이만으로 자원 경합률을 판단하기는 어려워요.

</details>

## Python 연동

```python
from matfm_live.md_speed import benchmark

def show_progress(case_index, step, seconds, rolling_mean_s):
    print(case_index, step, round(seconds, 4), round(rolling_mean_s, 4))

data = benchmark(steps=60, warmup=10, on_step=show_progress)
```

`case_index`는 0부터, 측정 구간의 `step`은 1부터 시작해요. 예열 중에는 진행 콜백을 호출하지 않아요.
