#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
mkdir -p .models
hash=74a4da8c9fdbcd15bd1f6d01d621410d31c6fc00986f5eb687824e7b93d7a9db
model=.models/director.gguf
if ! echo "$hash  $model" | sha256sum --check --status; then
  tmp=$(mktemp .models/director.XXXXXXXX)
  curl -fL --retry 2 https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct-GGUF/resolve/main/qwen2.5-0.5b-instruct-q4_k_m.gguf -o "$tmp"
  echo "$hash  $tmp" | sha256sum --check
  mv "$tmp" "$model"
fi
npm ci --prefix cinema --ignore-scripts
