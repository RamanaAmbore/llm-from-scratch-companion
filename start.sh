#!/usr/bin/env bash
# Starts the learning dashboard at http://127.0.0.1:8765 and opens it in your browser.
# First run: installs only a tiny bootstrap (uv + a Python 3.12 environment with the web server),
# then the page shows a setup form. Nothing large is installed until you answer it.
set -euo pipefail
cd "$(dirname "$0")"

if ! command -v git >/dev/null; then
  echo "git is required. Install it first (macOS: xcode-select --install)."; exit 1
fi
if ! command -v uv >/dev/null && [ ! -x "$HOME/.local/bin/uv" ]; then
  echo "==> Installing uv (a fast Python package manager)"
  curl -LsSf https://astral.sh/uv/install.sh | sh
fi
export PATH="$HOME/.local/bin:$HOME/.cargo/bin:$PATH"

if [ -x .venv/bin/python ]; then
  PY=.venv/bin/python
else
  echo "==> Creating a Python 3.12 environment (TensorFlow, used in chapters 5-7, needs 3.12 or older)"
  uv venv --python 3.12 .venv
  PY=.venv/bin/python
fi
uv pip install --quiet --python "$PY" -r requirements-dashboard.txt

( sleep 2; { command -v open >/dev/null && open http://127.0.0.1:8765; } || { command -v xdg-open >/dev/null && xdg-open http://127.0.0.1:8765; } || true ) >/dev/null 2>&1 &
exec "$PY" server.py
