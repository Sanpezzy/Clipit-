#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
export HF_HOME="$PWD/.models/hf" HF_HUB_DISABLE_XET=1
python3 - <<'PY'
import hashlib
from pathlib import Path
import app
from huggingface_hub import snapshot_download

revision = "d90ca5fe260221311c53c58e660288d3deb8d356"
digest = "dcb76c6586fc06cbdac6dd21f14cfd129cc4cdd9dce19bf4ffa62e59cbe6e6d1"
folder = app.cached_whisper_path()
if not folder:
    folder = Path(snapshot_download(
        "Systran/faster-whisper-tiny", revision=revision, cache_dir=app.ROOT / ".models",
        allow_patterns=["model.bin", "config.json", "tokenizer.json", "vocabulary.txt"],
    ))
checksum = hashlib.sha256()
with (folder / "model.bin").open("rb") as weights:
    for block in iter(lambda: weights.read(1024 * 1024), b""):
        checksum.update(block)
if checksum.hexdigest() != digest:
    raise SystemExit("Unexpected Whisper tiny checksum. Check the model version before using these weights.")
if app.cached_whisper_path() != folder:
    raise SystemExit("CLIPIT selected a different model cache. Check .models before continuing.")
app.speech_model()
print("Whisper tiny verified and loaded locally.")
PY
