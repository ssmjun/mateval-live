# 서버에서 모델 연결하기

등록된 모델의 가중치를 바꾸려면 **실험 실행 → 모델**에서 원하는 파일명이 붙은 항목을 고르세요. 새 모델은 아래 순서로 등록하세요.

## 새 모델 등록하기

아래 예시는 한 모델에 여러 체크포인트를 연결하는 방법이에요. 가중치가 고정됐다면 [고정 모델 등록 방법](studio.md#고정-모델-등록)을 참고하세요.

등록한 코드는 서버 계정 권한으로 실행돼요. 신뢰하는 코드만 연결하고 비공개 모델, 체크포인트, 내부 실행 기록은 공개 저장소에 올리지 마세요.

### 1. 평가에 맞는 함수 만들기

| 평가할 항목 | 서버에서 준비할 함수 | 반환값 |
|---|---|---|
| WBM 구조 최적화 | `make_calculator(*, checkpoint, device)` | ASE 계산기 |
| Matbench 물성 예측 | `make_model(task, *, checkpoint, device)` | 호출할 때마다 새로 만든 예측기 |

WBM 안정성 평가에는 에너지 기준이 필요해요. 검증을 마쳤을 때만 계산기와 기준 이름을 함께 반환하세요.

### 2. 목록에 표시할 이름과 파일 위치 정하기

프로젝트 폴더에 `models.local.json`을 만드세요. 기본 모델도 쓰려면 [models.json](../models.json)을 복사하고 `models` 배열에 아래의 `lab_ase` 항목을 추가하세요.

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

- `label`은 Studio에 표시할 이름, `module`은 서버에서 불러올 Python 모듈 이름이에요.
- `devices`에 `cuda`가 있으면 Studio는 모델에 `device="cuda"`를 전달해요. CPU 전용 모델은 `["cpu"]`로 지정하세요.
- 가중치는 `checkpoint_dir`에 지정한 폴더(예시에서는 `checkpoints/lab_ase/`)에 넣으세요.
- 물성 예측 모델이라면 `suites`에 `matbench`를 넣으세요. 일부 과제만 지원한다면 `"tasks": ["matbench_steels"]`처럼 직접 지정하세요. Studio가 모델 코드만으로 지원 과제를 모두 파악할 수는 없어요.

### 3. Studio 열기

```bash
python -m matfm_live studio --models models.local.json --checkpoints checkpoints
```

1. **실험 실행 → 모델**에서 **Lab ASE** 옆에 원하는 파일명이 있는 항목을 고르세요.
2. **평가 범위**에서 **Matbench Discovery**를 켜세요.
3. 가볍게 시험하려면 **물질 수**에 1을 입력하고 **평가 시작**을 누르세요.

설정 파일을 고쳤다면 Studio를 다시 시작하세요. 가중치만 추가했다면 **새로고침**을 누르세요.

<details>
<summary>모델에 전달되는 파일과 실행 기록</summary>

Studio는 실행마다 선택한 파일을 복사해 `checkpoint`로 전달해요. 다른 설정 파일도 필요하다면 Python 코드에 서버의 파일 경로를 지정하세요. 실행 기록에는 체크포인트 이름과 SHA-256이 남아요.

</details>

## .pt 파일로 평가하기

Studio는 `.pt` 파일을 `checkpoints/uploads/`에 보관해요. 파일을 열어 모델을 만들거나 실행하지 않고, 같은 이름의 파일도 덮어쓰지 않아요.

1. 직접 학습했거나 출처를 확인한 파일만 사용하세요. 모델 구조를 만들고 가중치를 읽는 코드를 준비하세요.
2. `models.local.json`에서 `extensions`를 `[".pt"]`로 바꾸고 `checkpoint_dir`에 실행용 폴더 이름을 적으세요.
3. `lab_ase`를 쓴다면 `checkpoints/uploads/`에 보관한 파일을 `checkpoints/lab_ase/`로 옮기세요.
4. 설정을 바꿨다면 Studio를 다시 시작하고 **실험 실행 → 모델**에서 등록한 모델을 고르세요.

`--checkpoints`로 다른 경로를 지정했다면 `checkpoints/` 대신 그 경로를 사용하세요. `uploads/`는 보관 전용으로 두세요.

## 서버에 파일 넣기

Studio는 기본 폴더 `checkpoints/`에서 5초마다 파일 목록을 갱신해요.

| 파일 | 지원 범위 | 장치 |
|---|---|---|
| `checkpoints/chgnet/chgnet-0.3.0.safetensors` | Matbench 물성 예측기, WBM 구조 최적화와 결정 안정성, MD 속도 측정 | GPU (CUDA) |
| `checkpoints/chgnet/chgnet-r2scan.safetensors` | Matbench 물성 예측기, WBM 구조 최적화와 힘 수렴률, MD 속도 측정 | GPU (CUDA) |
| `checkpoints/composition/periodic-pca-3.json` | Matbench 물성 예측기 | CPU |
| `checkpoints/composition/periodic-pca-6.json` | Matbench 물성 예측기 | CPU |

공용 폴더를 쓸 때는 아래 준비 명령의 `--out`과 Studio의 `--checkpoints`에 같은 경로를 지정하세요.

<details>
<summary>기본 파일을 준비하려면</summary>

`python start.py`로 열면 예제 파일을 자동으로 준비해요. 직접 준비하려면 프로젝트 폴더에서 아래 명령을 실행하세요. 기존 파일은 덮어쓰지 않아요.

```bash
python -m pip install -e ".[all]"
python scripts/prepare_checkpoints.py
python -m matfm_live studio --models models.json --checkpoints checkpoints
```

- 원소 임베딩만 쓰려면 설치 옵션은 `.[matbench]`로 바꾸고 준비 명령에 `--only composition`을 추가하세요. 두 JSON 파일로 강철 항복 강도 예측을 비교해 보세요.
- 과거 CHGNet 0.2.0 실험을 재현할 때만 `--include-legacy`를 추가하세요.

</details>

<details>
<summary>파일이 목록에 보이지 않는다면</summary>

- 전송 중에는 확장자 뒤에 `.part`를 붙이고, 끝나면 기존 파일과 겹치지 않는 이름으로 바꾸세요.
- 체크포인트 폴더와 모델별 폴더에는 실제 경로를 쓰세요. 링크, 숨김 파일, 빈 파일, 하위 폴더 안의 파일은 표시되지 않아요.
- 예제 파일은 기본적으로 만든 계정만 읽고 쓸 수 있어요. 공동 사용이 필요하면 서버 관리자와 접근 권한을 조정하세요.
- Studio에서 다운로드나 검증이 30초를 넘기면 서버 폴더에 직접 넣어 보세요.

</details>

## 파일 형식과 평가 방식

<details>
<summary>직접 학습한 CHGNet 저장하기</summary>

학습을 마친 모델(`trained_model`)의 가중치만 새 파일(`destination`)로 내보내세요.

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

[CHGNet 로더](../examples/chgnet_weights.py)는 파일에 기록된 버전으로 모델을 만들어요. 전체 `state_dict`를 담은 8 MiB 이하의 Safetensors 파일을 사용하세요. 텐서 이름, 모양, 자료형이 기준과 같고 모든 값이 유한해야 해요. 학습할 때 쓴 그래프 구성과 모델 설정도 확인하세요.

</details>

<details>
<summary>내 가중치로 어떤 점수를 얻을 수 있나요?</summary>

- **WBM**에서는 모델이 에너지, 힘, 응력을 계산하고 FIRE가 구조를 최적화해요. 내장 CHGNet 로더는 원본 0.3.0과 버전 및 모든 텐서가 일치할 때만 MP2020 기준으로 안정성과 에너지 오차를 계산해요. 가중치를 바꾸면 구조 점수와 힘 수렴률을 평가해요.
- **Matbench**에서는 [CHGNet](../examples/chgnet_probe.py)의 가중치를 고정하고 화학식이나 구조에서 특징을 추출해요. 각 훈련 폴드에서 입력을 표준화하고 선형 예측기를 새로 학습해요. 화학식만 쓰는 과제에서는 같은 조성의 원자 배치 차이를 구분할 수 없어요. 사전학습에 평가 시료가 포함됐는지도 확인하세요.

</details>

<details>
<summary>원소 임베딩 JSON 만들기</summary>

파일 크기는 최대 1 MiB예요. `format`은 `element-embedding-v1`로, `vectors`는 원자 번호 순서로 정렬한 숫자 배열(118행, 1~64열)로 지정하세요. 값은 유한하고 절댓값은 10⁶ 이하여야 해요.

[조성 모델 예제](../examples/composition_weights.py)는 주기율표의 원자 번호, 주기, 족, 블록 정보를 표준화한 뒤 PCA로 원소 벡터를 만들어요. 이때 Matbench 시료나 정답은 읽지 않아요. 구조가 주어져도 조성만 사용해요. 원자 비율을 가중치로 벡터의 평균과 표준편차를 구하고, 훈련 폴드마다 트리 32개로 구성된 ExtraTrees를 새로 학습해요.

</details>

## 공개 링크로 가져오기

| 출처 | 지원하는 HTTPS 주소 |
|---|---|
| Hugging Face | 공개 모델 기본 페이지, `/tree/main` 목록, `/blob/` 또는 `/resolve/` 파일 |
| GitHub | `raw.githubusercontent.com` 원본 파일, `/releases/download/` 릴리스 첨부 파일 |

Hugging Face 모델 페이지에서는 파일을 최대 30개까지 보여 줘요. 원하는 파일이 없으면 파일 주소를 직접 넣으세요.

## UMA

UMA는 접근 승인과 별도 실행 코드가 필요해요. Studio에 링크를 넣으면 연결 방법이 나와요.

1. [Meta UMA 모델 페이지](https://huggingface.co/facebook/UMA)에서 이용 조건을 확인하고 접근 권한을 신청하세요.
2. 계산 서버의 [Hugging Face CLI](https://huggingface.co/docs/huggingface_hub/en/guides/cli)에서 `hf auth login`으로 로그인하세요. `hf auth whoami`로 승인받은 계정인지 확인하세요. Studio나 공유 파일에 토큰을 넣지 마세요.
3. [FAIRChem 예시](https://github.com/facebookresearch/fairchem#readme)에 따라 재료용 ASE 계산기를 준비하세요. `make_calculator()`가 이 계산기를 반환하도록 만들고 `models.json`에 Discovery 모델로 등록하세요.
4. 서버를 다시 시작하고 작은 표본으로 확인하세요.

접근 승인을 받았어도 WBM 에너지 기준은 따로 검증해야 해요. 검증 전에는 계산기만 반환해 구조 최적화를 평가하세요.
