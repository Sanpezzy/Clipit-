#!/bin/sh
set -eu
PROJECT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
CLIPIT_PORT=${CLIPIT_PORT:-${PORT:-3001}}
export CLIPIT_PORT
cd "$PROJECT_DIR"
exec python3 app.py
