#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
python3 -m pip install --target .runtime --no-deps --upgrade piper-tts==1.9.2 Pillow==13.0.0
mkdir -p .models/voice
cd .models/voice
fetch_verified() {
  if echo "$2  $1" | sha256sum -c - 2>/dev/null; then return; fi
  curl -fsSL --retry 2 --max-time 180 "$3" -o "$1.part"
  echo "$2  $1.part" | sha256sum -c -
  mv "$1.part" "$1"
}
url=https://huggingface.co/rhasspy/piper-voices/resolve/main/en/en_US/ljspeech/medium/en_US-ljspeech-medium.onnx
fetch_verified voice.onnx 6f52a751e2349abe7a76735eb09dc1875298c77ea2342ffd2fef79ff81b87f22 "$url"
fetch_verified voice.onnx.json 141d612cc0a95ed7efc1ca936b845c2364967f2e9217c5dbfcf69fc4d6c65860 "$url.json"
fetch_verified flower.mp4 0cd83d944a6ca7822b4a8306cecc60a36e859b041f6702c6a1ad9ead78924451 https://raw.githubusercontent.com/mdn/interactive-examples/main/live-examples/media/cc0-videos/flower.mp4
