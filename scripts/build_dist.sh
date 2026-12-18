#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

echo "==> Building React/Vite frontend..."
(cd web && npm install --no-audit --no-fund && npm run build)

echo "==> Syncing compiled frontend & scenarios into src/takeover_sim/..."
rm -rf src/takeover_sim/_web_dist src/takeover_sim/_bundled_scenarios
mkdir -p src/takeover_sim/_web_dist src/takeover_sim/_bundled_scenarios
cp -R web/dist/. src/takeover_sim/_web_dist/
cp scenarios/*.toml src/takeover_sim/_bundled_scenarios/

echo "==> Building distributable Python wheel & sdist..."
rm -rf dist/
if command -v uv >/dev/null 2>&1; then
  uv build
elif [ -x .venv/bin/python ]; then
  .venv/bin/python -m pip install -q build
  .venv/bin/python -m build
else
  python3 -m build
fi

echo "==> Done! Distributables ready in dist/:"
ls -lh dist/
