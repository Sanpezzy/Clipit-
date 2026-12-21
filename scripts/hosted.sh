#!/bin/sh
set -eu
# Never start a public workspace with anonymous access.
: "${CLIPIT_AUTH_TOKEN:?Set CLIPIT_AUTH_TOKEN in hosting secrets before starting CLIPIT}"
export CLIPIT_HOST=0.0.0.0
export CLIPIT_PORT="${PORT:-${CLIPIT_PORT:-3001}}"
exec sh "$(dirname "$0")/start.sh"
