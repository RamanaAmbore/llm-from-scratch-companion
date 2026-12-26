#!/usr/bin/env bash
# Starts the learning dashboard (default http://127.0.0.1:8765) and opens it in your browser.
# First run: installs only a tiny bootstrap (uv + a Python 3.12 environment with the web server),
# then the page shows a setup form. Nothing large is installed until you answer it.
#
# Safe to run again at any time:
#   - a broken or missing Python environment is rebuilt
#   - a dashboard from an earlier run (this project's own, nothing else) is stopped and replaced
#   - if the dashboard crashes it is restarted (up to 2 times); Ctrl+C stops it for good
# Another port:  LLM_COMPANION_PORT=8766 ./start.sh
set -euo pipefail
cd "$(dirname "$0")"
PORT="${LLM_COMPANION_PORT:-8765}"

if ! command -v git >/dev/null; then
  echo "git is required. Install it first (macOS: xcode-select --install)."; exit 1
fi
if ! command -v uv >/dev/null && [ ! -x "$HOME/.local/bin/uv" ]; then
  echo "==> Installing uv (a fast Python package manager)"
  curl -LsSf https://astral.sh/uv/install.sh | sh
fi
export PATH="$HOME/.local/bin:$HOME/.cargo/bin:$PATH"
PY=.venv/bin/python

# A usable environment is Python 3.10 to 3.12 (TensorFlow, used in chapters 5-7, does not support 3.13+).
venv_ok() { [ -x "$PY" ] && "$PY" -c 'import sys; assert (3, 10) <= sys.version_info[:2] <= (3, 12)' 2>/dev/null; }
if ! venv_ok; then
  if [ -e .venv ]; then echo "==> The Python environment is broken or the wrong version. Rebuilding it."; rm -rf .venv; fi
  echo "==> Creating a Python 3.12 environment"
  uv venv --python 3.12 .venv
fi

if ! uv pip install --quiet --python "$PY" -r requirements-dashboard.txt; then
  echo "==> Install failed. Trying once more."
  sleep 2
  if ! uv pip install --quiet --refresh --python "$PY" -r requirements-dashboard.txt; then
    if "$PY" -c 'import fastapi, uvicorn, pypdf' 2>/dev/null; then
      echo "==> Could not reach the package index. Continuing with what is already installed."
    else
      echo "Could not install the dashboard's packages. Check your internet connection and run ./start.sh again."; exit 1
    fi
  fi
fi

( sleep 3; { command -v open >/dev/null && open "http://127.0.0.1:$PORT"; } || { command -v xdg-open >/dev/null && xdg-open "http://127.0.0.1:$PORT"; } || true ) >/dev/null 2>&1 &

crashes=0
while true; do
  began=$(date +%s)
  code=0
  "$PY" server.py || code=$?
  case "$code" in
    0|130|143) exit 0 ;;   # normal stop or Ctrl+C
    2) exit 2 ;;           # the port belongs to another program; the message above says what to do
  esac
  [ $(( $(date +%s) - began )) -gt 60 ] && crashes=0
  crashes=$(( crashes + 1 ))
  if [ "$crashes" -ge 3 ]; then
    echo "The dashboard keeps stopping (exit code $code). The error above says why."; exit "$code"
  fi
  echo "==> The dashboard stopped unexpectedly (exit code $code). Restarting ($crashes of 2)..."
  sleep 2
done
