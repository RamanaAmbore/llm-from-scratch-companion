#!/usr/bin/env bash
# Syncs the author's code with GitHub, shows what is new, reinstalls libraries for your chosen setup,
# re-runs the checks, and records the verified commit in UPSTREAM_VERIFIED.
set -euo pipefail
cd "$(dirname "$0")"
export PATH="$HOME/.local/bin:$HOME/.cargo/bin:$PATH"
CODE="LLMs-from-scratch"
PY=.venv/bin/python; [ -x "$PY" ] || PY="$CODE/.venv/bin/python"
[ -d "$CODE/.git" ] || { echo "Run ./setup.sh first."; exit 1; }

git -C "$CODE" fetch origin main
if [ -n "$(git -C "$CODE" status --porcelain --untracked-files=no)" ]; then
  echo "Files inside $CODE/ were edited; not updating. Restore them with: git -C $CODE checkout -- ."; exit 1
fi
OLD=$(git -C "$CODE" rev-parse --short HEAD)
git -C "$CODE" checkout --quiet main
git -C "$CODE" merge --ff-only origin/main
NEW=$(git -C "$CODE" rev-parse --short HEAD)
if [ "$OLD" = "$NEW" ]; then echo "Already up to date ($NEW)."; else
  echo "Updated $OLD -> $NEW. What is new:"; git -C "$CODE" log --format='  %ad %s' --date=short "$OLD..$NEW"
fi

mkdir -p runs
"$PY" - <<'PYEOF'
import json, pathlib, server
cfg = server.load_config() or server.DEFAULT_CONFIG
pathlib.Path("runs/requirements-selected.txt").write_text("\n".join(server.requirements_for(cfg)) + "\n")
PYEOF
uv pip install --python "$PY" -r runs/requirements-selected.txt -r requirements-dashboard.txt
uv pip install --python "$PY" -e "$CODE"
"$PY" server.py --refresh-outline
"$PY" -m pytest tests -q -p no:cacheprovider
git -C "$CODE" rev-parse HEAD > UPSTREAM_VERIFIED
echo "Verified against the author's code at $NEW. (UPSTREAM_VERIFIED updated)"
