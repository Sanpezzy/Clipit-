#!/bin/sh
# Use isolated databases and local media. Never dispatch a real post.
set -eu
cd "$(dirname "$0")/.."
export CLIPIT_RESEARCH=0 CLIPIT_ANALYTICS=0 CLIPIT_LIVE_POSTS=0
python3 -c 'import app; assert app.speech_model_ready(), "Run sh scripts/prepare-captions.sh first"'
for script in web/*.js; do node --check "$script"; done
node --test cinema/motion.test.mjs
python3 -m unittest discover -s tests
CLIPIT_TEST_MEDIA=1 python3 -u scripts/check-interface.py
