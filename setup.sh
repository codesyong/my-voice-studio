#!/bin/zsh
# 개발 준비: 파이썬 환경(.venv)과 변환 모델(models/)을 받는다. 약 2.5GB.
set -e
cd ${0:A:h}
for c in uv cargo; do command -v $c >/dev/null || { echo "$c 가 필요해요: brew install uv rust"; exit 1; }; done
uv venv -q --allow-existing --python 3.11 --managed-python .venv
# 쓰지 않는 패키지(gradio, GPL인 pykakasi 등)가 딸려 오지 않게 목록에 있는 것만 설치한다
uv pip install -q --python .venv/bin/python --no-deps -r engine/requirements.txt
.venv/bin/python - <<'P'
import shutil
from pathlib import Path
from huggingface_hub import hf_hub_download
Path("models").mkdir(exist_ok=True)
for f in ("s3gen.safetensors", "conds.pt"):
    if not Path("models", f).exists():
        shutil.copyfile(hf_hub_download("ResembleAI/chatterbox", f), Path("models", f))
P
echo "준비 끝. 이제 ./build.sh 를 실행하세요."
