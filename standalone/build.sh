#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
npm --prefix standalone ci --ignore-scripts --no-audit --no-fund
node standalone/build.mjs
uv build --wheel --out-dir dist
uv run --no-project --python 3.12 python standalone/verify.py
