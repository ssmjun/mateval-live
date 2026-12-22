# 서버에서 모델 연결하기

이미 등록된 모델을 쓰거나 파일만 바꿀 때는 [Studio의 모델 선택 화면](checkpoints.md)에서 시작하세요.

## 새 모델 등록하기

내 모델을 처음 연결할 때는 **모델을 실행할 Python 코드**와 **목록에 표시할 설정** 두 가지가 필요합니다. 아래는 체크포인트를 바꿔 가며 평가하는 예입니다. 파일을 바꾸지 않는 모델이라면 [고정 모델 등록](studio.md#고정-모델-등록)을 참고하세요.

### 1. 평가에 맞는 함수 만들기

| 평가할 항목 | 서버에서 준비할 함수 |
|---|---|
| WBM 구조 최적화 | [`make_calculator(*, checkpoint, device)`](wbm.md#내-모델-연결)에서 ASE 계산기를 반환합니다. |
| Matbench 물성 예측 | [`make_model(task, *, checkpoint, device)`](matbench.md#우리-모델-연결)에서 호출할 때마다 새 예측기를 반환합니다. |

WBM 안정성까지 채점하려면 에너지 기준을 먼저 검증하세요. 검증이 끝났을 때만 계산기와 기준 이름을 함께 반환합니다.

### 2. 목록에 표시할 이름과 파일 위치 정하기

프로젝트 폴더에 `models.local.json`을 만드세요. 기본 모델도 함께 쓰려면 [models.json](../models.json)을 복사한 뒤 `models` 배열에 아래 예시의 모델을 추가하세요.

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

- `label`은 Studio에서 볼 이름입니다. `module`에는 서버에서 불러올 수 있는 Python 모듈 이름을 적으세요.
- `checkpoint_dir`은 체크포인트를 넣을 폴더입니다. 위 예시에서는 `checkpoints/lab_ase/`에 파일을 넣습니다.
- 물성 예측 모델은 `suites`에 `matbench`를 넣으세요. 일부 과제만 지원한다면 `"tasks": ["matbench_steels"]`처럼 과제 이름을 지정하세요. Studio가 코드만으로는 지원 범위를 모두 알아내기 어렵습니다.

### 3. Studio 열기

```bash
python -m matfm_live studio --models models.local.json --checkpoints checkpoints
```

Studio에 등록한 모델이 하나라면 **Lab ASE**가 바로 선택됩니다. 여러 모델을 등록했다면 **실험 실행 → 다른 모델 보기**에서 **Lab ASE**를 고르세요. 설정 파일을 고친 뒤에는 Studio를 다시 시작하세요.

Studio는 작업마다 선택한 파일을 복사해 `checkpoint`로 전달합니다. 모델에 다른 설정 파일도 필요하다면 Python 코드에서 서버의 파일 위치를 지정하세요. 실행 기록에는 체크포인트 이름과 SHA-256이 남습니다.

등록한 코드는 서버 계정의 권한으로 실행됩니다. 신뢰하는 코드만 연결하고, 비공개 모델과 체크포인트, 내부 실행 기록은 공개 저장소에 올리지 마세요.

## .pt 파일로 평가하기

Studio에 올린 `.pt` 파일은 기본적으로 `checkpoints/uploads/`에 저장돼요. 저장할 때 파일 내용을 읽어 모델을 만들거나 실행하지 않아요. 같은 이름의 파일은 덮어쓰지 않아요.

1. 직접 학습했거나 출처를 확인한 파일만 사용하세요. 이 파일을 만든 모델의 구조와 가중치를 읽는 코드가 필요해요.
2. [새 모델 등록하기](#새-모델-등록하기) 예시에서 `extensions`를 `[".pt"]`로 바꾸세요. `checkpoint_dir`은 예시처럼 `lab_ase` 등 실행용 폴더를 지정하세요.
3. 서버에서 파일을 `checkpoints/uploads/`에서 `checkpoints/lab_ase/`로 옮기세요. 등록 설정을 바꿨다면 Studio를 다시 열고 **다른 모델 보기**에서 해당 모델을 고르세요.

`--checkpoints`를 지정했다면 위 경로의 `checkpoints/`는 지정한 폴더로 바꿔 읽으세요. `uploads/`는 보관 전용으로 두세요.

## 서버에 파일 넣기

기본 저장 위치는 `checkpoints/`입니다. 아래 폴더에 파일을 직접 넣으면 Studio가 5초마다 목록을 갱신합니다.

| 파일 | 지원 범위 | 장치 |
|---|---|---|
| `checkpoints/chgnet/chgnet-0.3.0.safetensors` | Matbench 물성 예측기, WBM 구조 최적화와 안정성, MD 속도 | CPU 또는 CUDA |
| `checkpoints/chgnet/chgnet-r2scan.safetensors` | Matbench 물성 예측기, WBM 구조와 수렴률, MD 속도 | CPU 또는 CUDA |
| `checkpoints/composition/periodic-pca-3.json` | Matbench 물성 예측기 | CPU |
| `checkpoints/composition/periodic-pca-6.json` | Matbench 물성 예측기 | CPU |

공용 폴더를 쓸 때는 아래 준비 명령의 `--out`과 Studio의 `--checkpoints`에 같은 경로를 지정하세요.

<details>
<summary>기본 파일을 준비하려면</summary>

설치 후 `python start.py`를 실행하면 예제 파일을 자동으로 준비합니다. 직접 준비하려면 저장소 폴더에서 아래 명령을 사용하세요. 같은 이름의 파일은 그대로 유지합니다.

```bash
python -m pip install -e ".[all]"
python scripts/prepare_checkpoints.py
python -m matfm_live studio --models models.json --checkpoints checkpoints
```

원소 임베딩 예제만 필요하다면 설치 옵션은 `.[matbench]`, 준비 명령의 추가 옵션은 `--only composition`입니다. `periodic-pca-3.json`과 `periodic-pca-6.json`으로 강철 항복 강도를 각각 평가해 비교할 수 있습니다. 과거 CHGNet 0.2.0 실험을 재현할 때만 `--include-legacy`를 추가하세요.

</details>

<details>
<summary>파일이 목록에 보이지 않는다면</summary>

전송 중에는 확장자 뒤에 `.part`를 붙이고 완료 후 최종 이름으로 변경하세요. 목록을 새로고침하면 새 파일을 선택할 수 있습니다. 모델 설정 파일을 바꾸면 서버를 다시 시작하세요.

체크포인트 루트와 하위 디렉터리는 실제 경로를 사용합니다. 링크 파일, 숨김 파일, 빈 파일과 하위 폴더의 파일은 표시하지 않습니다. 예제 생성 파일은 기본적으로 생성 계정에만 읽기와 쓰기가 허용됩니다. 공동 접근이 필요하면 서버 관리자와 접근 권한을 조정하세요.

같은 이름의 파일을 새로 올릴 때는 다른 이름을 쓰세요. 대시보드에서 다운로드나 검증이 30초를 넘기면 서버 폴더에 직접 넣어 보세요.

</details>

## 파일 형식과 평가 방식

<details>
<summary>직접 학습한 CHGNet 저장하기</summary>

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

[CHGNet 로더](../examples/chgnet_weights.py)는 파일에 기록된 버전에 맞춰 모델을 만듭니다. 전체 `state_dict`가 담긴 8 MiB 이하의 Safetensors 파일이 필요합니다. 텐서의 이름, 모양, 자료형이 기준과 같고 모든 값이 유한해야 합니다. 학습할 때 쓴 그래프 구성과 모델 설정도 확인하세요.

</details>

<details>
<summary>내 가중치로 어떤 점수를 얻을 수 있나요?</summary>

- **WBM**에서는 모델이 에너지, 힘, 응력을 계산하고 FIRE가 구조를 최적화합니다. 내장 CHGNet 로더는 원본 0.3.0과 버전 및 모든 텐서가 일치할 때만 MP2020 기준으로 안정성과 에너지 오차를 계산합니다. 가중치를 바꾸면 구조 점수와 수렴률을 평가합니다.
- **Matbench**에서는 [CHGNet](../examples/chgnet_probe.py)의 가중치를 고정하고 화학식이나 구조에서 특징을 추출합니다. 각 훈련 폴드에서 입력을 표준화하고 선형 예측기를 새로 학습합니다. 화학식만 쓰는 과제에서는 같은 조성의 원자 배치 차이를 구분할 수 없습니다. 사전학습에 평가 시료가 포함됐는지도 확인하세요.

</details>

<details>
<summary>원소 임베딩 JSON 만들기</summary>

파일 크기는 최대 1 MiB입니다. `format`은 `element-embedding-v1`로, `vectors`는 원자 번호 순서대로 118행과 1~64열을 가진 숫자 배열로 지정하세요. 값은 유한해야 하고 절댓값은 10⁶ 이하여야 합니다.

[조성 모델 예제](../examples/composition_weights.py)는 주기율표의 원자 번호, 주기, 족, 블록 정보를 표준화한 뒤 PCA로 원소 벡터를 만듭니다. 이때 Matbench 시료나 정답은 읽지 않습니다. 구조가 주어져도 조성만 사용합니다. 원자 비율을 가중치로 벡터의 평균과 표준편차를 구하고, 훈련 폴드마다 32개 트리로 구성된 ExtraTrees를 새로 학습합니다.

</details>

## 공개 링크로 가져오기

| 출처 | 지원하는 HTTPS 주소 |
|---|---|
| Hugging Face | 공개 모델 기본 페이지, `/tree/main` 목록, `/blob/` 또는 `/resolve/` 파일 |
| GitHub | `raw.githubusercontent.com` 원본 파일, `/releases/download/` 릴리스 첨부 파일 |

Hugging Face 모델 페이지에서는 파일 후보를 최대 30개까지 보여줍니다. 원하는 파일이 보이지 않으면 파일 주소를 직접 넣으세요.

## UMA

**UMA는 별도 실행 코드와 접근 승인이 필요합니다.** 링크를 붙여 넣으면 연결 방법이 표시됩니다.

1. [Meta UMA 모델 페이지](https://huggingface.co/facebook/UMA)에서 이용 조건을 확인하고 접근 권한을 신청합니다.
2. 승인받은 계정으로 계산 서버의 [Hugging Face CLI](https://huggingface.co/docs/huggingface_hub/en/guides/cli)에서 `hf auth login`을 실행합니다. `hf auth whoami`로 계정을 확인합니다. 대시보드나 공유 파일에는 토큰을 넣지 마세요.
3. [FAIRChem 예시](https://github.com/facebookresearch/fairchem#readme)를 따라 재료용 ASE 계산기를 준비합니다. [고정 모델 등록](studio.md#고정-모델-등록)에서 `make_calculator()`로 계산기를 반환하고 `models.json`에 Discovery 모델로 등록합니다. 서버를 다시 시작하고 작은 표본으로 확인하세요.

접근 승인과 WBM 에너지 기준 검증은 별도입니다. 에너지 기준을 검증하기 전에는 계산기만 반환해 구조 최적화를 평가하세요.
