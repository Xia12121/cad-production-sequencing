#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
if command -v uv >/dev/null; then
  [[ -x .venv/bin/python ]] || uv venv --python 3.12 .venv
  uv pip install -p .venv/bin/python -r requirements.lock
else
  python3.12 -m venv .venv
  .venv/bin/python -m pip install -r requirements.lock
fi
