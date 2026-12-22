# MD 한 스텝에 걸리는 시간 측정

`matfm_live.md_speed`는 ASE의 **Velocity Verlet** 적분기로 원자의 위치와 운동량을 직접 갱신한다. 점수에 쓰인 구조 최적화와 별도로 수행하는 속도 검사다. Matbench Discovery의 공식 MD 점수, 복잡한 용매계의 예상 속도, 장시간 에너지 보존 검증과는 구분한다.

## 실행

Python 3.12에서 프로젝트 루트에 가상환경을 만들고 `python -m pip install -e ".[chgnet]"`을 실행한다. Linux 또는 macOS에서 데모와 같은 조건을 쓰려면 다음과 같이 실행한다.

```bash
OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 \
python -m matfm_live.md_speed --model chgnet --device cpu \
  --warmup 10 --steps 60 --dt-fs 1 --temperature-K 300 --seed 42 \
  --out md-timing.json
```

기본값은 준비 8스텝과 측정 50스텝이다. `--small-only`를 쓰면 10원자 셀만 측정한다. 기존 결과 파일은 덮어쓰지 않는다. `--model my_model`은 로컬 모듈의 `make_calculator()`를 호출한다. `--model my_model:factory`도 가능하다. 신뢰하는 모듈만 지정한다. ASE 계산기 또는 `(계산기, 에너지 기준)`을 반환한다. 이 속도 검사에는 에너지 기준을 변환하는 작업이 없다. 사용자 계산기의 장치 선택과 계산 스레드는 직접 설정한다. GPU 측정 시 PyTorch CUDA 또는 MPS에서 동기화할 수 있도록 실제 장치를 지정한다.

```bash
python -m matfm_live report runs/trial/discovery.jsonl --md-timing md-timing.json -o timings.html
```

로그 경로는 실제 평가 기록에 맞게 바꾼다. 보고서에 첨부하는 속도 측정 파일은 어떤 모델, 장치에서 나온 것인지 확인한다.

## 무엇을 측정하는가

- 출발점은 [WBM 가공 자료](wbm.md)의 `wbm-4-26499` Yb₂CrSbO₆ DFT 최종 구조다. **속도 측정에만** 이 구조를 사용한다. Discovery 예측의 시작 좌표는 WBM 초기 구조다.
- 기본 셀은 10개 원자, 두 번째 셀은 세 격자축을 각각 두 배로 복제한 80개 원자다. 주기경계와 고정 셀을 사용한다.
- 속도는 Maxwell–Boltzmann 분포에서 생성하고 중심 운동량을 제거한 뒤 ASE 온도 기준으로 초기 300 K를 맞춘다. 이후 NVE이므로 온도가 변할 수 있다. 준비 스텝은 계산 경로를 데우기 위한 것이며 열평형의 근거가 아니다.
- 초기 힘을 한 번 계산한다. 매 스텝은 앞에서 계산한 힘을 재사용하고 위치를 갱신한 뒤 새 힘을 한 번 요청하고 운동량을 갱신한다. 기록한 호출 수는 ASE 계산기 경계의 요청 수다. 앙상블이나 내부 반복을 쓰는 모델의 실제 신경망 호출 횟수는 달라질 수 있다.
- `times_s`는 한 스텝의 적분, 이웃 구성 및 새 힘 계산 등의 벽시계 시간이다. 모델 로드, 각 크기의 첫 힘 요청, 준비 스텝, 화면 갱신 및 파일 저장은 해당 값에서 제외한다. `model_load_s`는 계산기 생성에 필요한 import와 모델 초기화를 포함한다. 같은 계산기로 두 크기를 순서대로 측정한다.
- 초당 스텝은 측정 스텝 수를 총 측정 시간으로 나눈 값이다. 90백분위는 정렬한 관측 시간을 선형 보간한다. 물리적 시간 1 ps에 필요한 벽시계 시간은 `ceil(1000 / dt_fs) × mean_s`로 추정한다. 1 fs 조건에서는 1 ps에 1,000스텝이 필요하다. 1 ps와 10 ps 수치는 실측한 짧은 구간에서 외삽한 값이다.
- 공유 CPU에서 다른 프로세스, 이웃 수, 원소 조성, 모델 정밀도, 하드웨어와 입출력 비용에 따라 달라진다. `measured_process_cpu_s`는 현재 프로세스가 쓴 CPU 시간, `measured_wall_s`는 측정한 벽시계 시간이다. 두 값의 차이를 단독으로 자원 경합률로 해석하지 않는다. 한 번의 실행에서 스텝별 편차를 보여주므로 사양 간 비교에는 같은 입력에서 여러 번 반복한다.

## Python 연동

```python
from matfm_live.md_speed import benchmark

def show_progress(case_index, step, seconds, rolling_mean_s):
    print(case_index, step, round(seconds, 4), round(rolling_mean_s, 4))

data = benchmark(steps=60, warmup=10, on_step=show_progress)
```

`case_index`는 0부터, 측정 구간의 `step`은 1부터 시작한다. 진행 콜백은 준비 단계에는 호출하지 않는다.

## 예제 실행 결과

공유 Intel Xeon Platinum 8573C CPU, PyTorch 2.13.0+cpu 한 스레드, CHGNet 0.3.0 가중치, chgnet 0.4.2, ASE 3.30.0 조합으로 위의 준비 10회와 측정 60회를 실행했다. 각 셀에서 초기 힘 1회와 적분 70회를 포함해 총 71번씩 힘을 요청했다.

| 원자 수 | 중앙값 (초/스텝) | 평균 | 90백분위 | 스텝/초 | 1 ps 추정 | 10 ps 추정 |
|---:|---:|---:|---:|---:|---:|---:|
| 10 | 0.134 | 0.141 | 0.151 | 7.092 | 2분 21초 | 23분 30초 |
| 80 | 1.151 | 1.229 | 1.611 | 0.813 | 20분 29초 | 3시간 24분 53초 |

모델 생성 8.69초, 초기 힘 계산 0.97초와 7.58초, 준비 적분 1.67초와 14.22초는 표에서 제외했다. 10원자와 80원자의 마지막 온도는 각각 약 513 K와 441 K였다. DFT 구조에서 출발한 짧은 NVE 궤적이므로 300 K 평형 상태의 물성이나 장기 안정성에 관한 결론은 낼 수 없다.

## 1,000스텝 별도 검증

같은 조건에서 10원자 셀을 10스텝 예열한 뒤 1,000스텝을 새로 측정했다. 1 fs × 1,000 = 1 ps = 10⁻¹²초의 물리 시간에 평균 0.14194초/step, 실측 합계 141.94초가 소요됐다. 60스텝 측정으로 추정한 141.00초와의 차이는 약 0.94초다. 80원자는 60스텝만 측정했으므로 1,000스텝에 약 20분 29초라는 값은 추정치다.

```bash
python -m matfm_live.md_speed --small-only --steps 1000 --warmup 10 --dt-fs 1 --out md-check.json
python -m matfm_live report runs/trial/discovery.jsonl --md-timing md-timing.json --md-check md-check.json -o check.html
```
