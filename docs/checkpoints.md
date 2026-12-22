# 체크포인트 선택과 평가

## 내 파일 가져오기

**드래그해서 추가**　**실험 실행**에서 **체크포인트를 놓거나 파일 선택** 영역에 아래 형식의 파일 한 개를 놓으세요. 접속한 Studio 서버가 내용을 검증해 해당 폴더에 저장하고 선택합니다. 이미 같은 이름이 있다면 다른 이름을 사용하세요. 다른 계열의 모델은 [자체 모델 연결](#자체-모델-연결)을 참고하세요.

**폴더에서 선택**　`python start.py`로 시작하면 저장소의 `checkpoints/`를 확인합니다. CHGNet은 `chgnet/`, 원소 임베딩은 `composition/`에 넣으세요. **실험 실행** 화면에 5초 안에 나타납니다.

**공개 링크로 추가**　**실험 실행 → 체크포인트 → ＋ 링크로 추가**에서 공개된 HTTPS 파일 주소를 붙여 넣고 **가져오기**를 누르세요. 서버에서 형식과 내용을 확인한 파일이 해당 폴더에 저장되고 자동 선택됩니다. 장치와 과제를 확인하고 **평가 시작**을 누르세요.

| 모델 | 파일 형식 | 최대 크기 |
|---|---|---:|
| CHGNet | 전체 상태를 담은 `.safetensors` | 8 MiB |
| 조성 기반 예제 | `element-embedding-v1` 형식의 `.json` | 1 MiB |

지원 주소는 Hugging Face 공개 모델의 `/resolve/` 파일, GitHub 릴리스의 `/releases/download/` 파일과 `raw.githubusercontent.com`의 원본 파일입니다. 일반 파일 보기 페이지, 인증이 필요한 주소, 내부 서버 주소는 지원하지 않습니다. 비공개 가중치는 서버 폴더를 사용하세요. 같은 이름의 파일은 덮어쓰지 않습니다. 다운로드와 검증이 30초를 넘기면 폴더로 직접 복사하세요.

## 처음 사용하는 연구원

이 저장소를 복제하고 프로젝트 루트에서 실행하세요. 두 번째 명령은 설치한 CHGNet의 0.3.0과 r²SCAN 가중치를 Safetensors로 내보내고 주기율표로부터 원소 임베딩 두 개를 만듭니다. 같은 이름의 파일은 보존합니다.

```bash
python -m pip install -e ".[all]"
python scripts/prepare_checkpoints.py
python -m matfm_live studio --models models.json --checkpoints checkpoints
```

- **가벼운 확인**에는 조성 모델을 고르고 `periodic-pca-3.json`으로 강철 항복 강도 과제를 실행하세요. 이후 `periodic-pca-6.json`을 골라 같은 과제를 실행하면 다른 원소 벡터에서 계산한 예측을 비교할 수 있습니다. 이 경로만 사용하면 설치 옵션은 `.[matbench]`, 준비 명령의 추가 옵션은 `--only composition`입니다.
- **한 체크포인트로 두 벤치마크**를 보려면 CHGNet 체크포인트 모델을 고르고 `chgnet-0.3.0.safetensors`를 선택하세요. 처음에는 Matbench 과제 하나와 WBM 구조 한 개가 적당합니다. 구조 입력은 원자 수와 조성, 장치에 따라 오래 걸릴 수 있습니다.
- **연구실 공용 서버**에서는 `--checkpoints`에 서버의 실제 루트 경로를 지정합니다. 예제 준비 명령의 `--out`에도 같은 경로를 지정할 수 있습니다. 기본 설정에서 전체 파일 위치는 다음과 같습니다.

| 파일 | 지원 범위 | 장치 |
|---|---|---|
| `checkpoints/chgnet/chgnet-0.3.0.safetensors` | Matbench 물성 예측기, WBM 구조 최적화와 안정성, MD 속도 | CPU 또는 CUDA |
| `checkpoints/chgnet/chgnet-r2scan.safetensors` | Matbench 물성 예측기, WBM 구조·수렴률, MD 속도 | CPU 또는 CUDA |
| `checkpoints/composition/periodic-pca-3.json` | Matbench 물성 예측기 | CPU |
| `checkpoints/composition/periodic-pca-6.json` | Matbench 물성 예측기 | CPU |

추가 파일은 같은 형식에 해당하는 폴더에 넣습니다. 전송 중에는 확장자 뒤에 `.part`를 붙이고 완료 후 최종 이름으로 변경하세요. 목록을 새로고침하면 새 파일을 선택할 수 있습니다. 모델 설정 파일을 바꾸면 서버를 다시 시작하세요. 체크포인트 루트와 하위 디렉터리는 실제 경로를 사용합니다. 링크 파일, 숨김 파일, 빈 파일과 하위 폴더의 파일은 표시하지 않습니다. 예제 생성 파일은 기본적으로 생성 계정에만 읽기·쓰기가 허용됩니다. 공동 접근이 필요하면 서버 관리자와 접근 권한을 조정하세요.

## 실제로 평가되는 것

**CHGNet**은 [examples/chgnet_weights.py](../examples/chgnet_weights.py)에서 파일의 메타데이터에 맞춰 설치된 CHGNet을 사용해 모델을 구성한 뒤 선택한 파일의 모든 텐서를 검증하고 적용합니다. 파일은 전체 `state_dict`를 담은 8 MiB 이하의 Safetensors여야 합니다. 이름, 모양, 자료형이 기준과 일치해야 하고 모든 값이 유한해야 합니다. 새 모델이나 다른 학습 버전의 가중치를 올릴 때 학습에 쓴 그래프 구성과 모델 설정도 일치하는지 확인하세요.

- **WBM**에서는 이 모델이 에너지·힘·응력을 계산하고 FIRE가 구조를 최적화합니다. CHGNet 0.3.0과 모든 텐서가 같고 해당 버전으로 로드할 때만 이 예제는 MP2020 기준으로 안정성과 에너지 오차를 계산합니다. 변경된 가중치는 구조 점수와 수렴률을 평가합니다. 별도로 기준 에너지를 검증한 경우 [WBM 계산기 규약](wbm.md)에 맞춰 전용 어댑터를 등록하세요.
- **Matbench**에서는 [examples/chgnet_probe.py](../examples/chgnet_probe.py)가 체크포인트를 고정하고 화학식 입력은 원소 벡터의 조성 가중평균, 구조 입력은 결정 벡터를 추출합니다. 과제별로 각 훈련 폴드 안에서 표준화와 선형 예측기를 새로 학습합니다. 점수는 이 조합의 성능입니다. 조성만 입력하는 과제에서는 원자 배치 차이를 구별할 수 없습니다. 사전학습 데이터가 평가 시료를 포함했는지도 별도 확인하세요.
- **조성 모델**은 [examples/composition_weights.py](../examples/composition_weights.py)에서 118개 원소의 원자 번호·주기·족·블록 정보를 표준화하고 PCA로 만든 벡터를 사용합니다. 벡터별 평균과 표준편차를 원자 비율로 가중해 입력값으로 사용하며, 구조 입력에서도 조성만 사용합니다. 훈련 폴드마다 ExtraTrees 32개 트리로 새 예측기를 학습합니다. 예제 벡터를 만들 때 Matbench 시료나 정답은 읽지 않습니다. JSON의 `format`은 `element-embedding-v1`, `vectors`는 원자 번호 순으로 118행, 1~64열인 유한한 숫자 행렬입니다. 각 값의 절댓값은 10⁶ 이하, 파일은 1 MiB 이하여야 합니다.

[MACE와 MatterSim을 추가하는 방법](public-models.md)도 확인하세요. CHGNet 0.2.0은 이전 결과를 재현할 때만 `--include-legacy`로 준비합니다.

## 자체 모델 연결

호환되는 CHGNet을 학습한 경우 학습 환경에서 아래처럼 가중치만 내보낼 수 있습니다. `trained_model`은 학습을 마친 메모리상의 모델이고 `destination`은 새로운 파일 경로입니다.

```python
from pathlib import Path
from safetensors.torch import save

destination = Path("new-version.safetensors")
version = "0.3.0"  # r²SCAN 계열의 경우 "r2scan"
state = {name: value.detach().cpu().contiguous()
         for name, value in trained_model.state_dict().items()}
with destination.open("xb") as stream:
    stream.write(save(state, metadata={"chgnet_version": version}))
```

다른 모델 계열에는 해당 구조와 전처리 방법을 아는 Python 모듈을 한 번 등록하세요. Studio는 등록한 `suites`와 `tasks`를 로컬 코드에서 확인할 수 있는 예측 함수와 대조해 지원하지 않는 선택지를 비활성화합니다. 동적으로 불러오는 모듈이나 `make_model(task)` 내부의 제한은 자동 확인하기 어려우므로 가능한 과제를 `tasks`에 명시하세요. 모델 코드는 서버에서 import할 수 있는 비공개 모듈에 두고 설정은 `models.local.json`에 저장할 수 있습니다.

```json
{
  "models": [
    {
      "id": "lab_ase",
      "label": "Lab ASE",
      "module": "lab_models.ase_adapter",
      "suites": ["discovery"],
      "devices": ["cpu", "cuda"],
      "checkpoint_dir": "lab_ase",
      "extensions": [".safetensors"]
    }
  ]
}
```

```bash
python -m matfm_live studio --models models.local.json --checkpoints checkpoints
```

- `make_calculator(*, checkpoint, device)`는 ASE 계산기 또는 에너지 기준을 검증한 경우 계산기와 기준 이름의 튜플을 반환합니다. 모델 파일은 `checkpoints/lab_ase/`에 둡니다.
- 물성 예측은 `suites`에 `matbench`를 넣고 `make_model(task, *, checkpoint, device)`를 구현합니다. 예측 가능 과제가 제한적이면 `tasks`에 `["matbench_steels"]`처럼 과제 ID를 명시합니다. 각 호출은 독립적인 예측기를 반환해야 합니다. [입력과 채점 규약](matbench.md)을 참조하세요.
- 작업별로 선택한 파일의 임시 사본을 만들며 함수에 전달되는 `checkpoint`는 해당 사본의 경로입니다. 옆 파일, 설정, 토크나이저 등이 필요하다면 어댑터에서 서버 측 경로를 명시하세요. 실행 기록의 파일명과 SHA-256으로 사용한 가중치를 확인할 수 있습니다.
- 사용자 모듈은 서버의 Python 실행 계정 권한으로 동작합니다. 신뢰할 수 있는 모듈만 등록하세요. 공개 저장소에는 체크포인트와 비공개 설정, 내부 평가 기록을 포함하지 마세요.
