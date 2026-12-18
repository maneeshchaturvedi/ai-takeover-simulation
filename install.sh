#!/usr/bin/env bash
# One-command installer for takeover-sim (Crisis Situation Room + CLI)
# Usage:
#   curl -fsSL https://raw.githubusercontent.com/maneeshchaturvedi/ai-takeover-simulation/main/install.sh | bash
set -euo pipefail

REPO_SPEC="takeover-sim[web] @ git+https://github.com/maneeshchaturvedi/ai-takeover-simulation.git"

echo "Installing takeover-sim (Crisis Situation Room + CLI)..."

if command -v uv >/dev/null 2>&1; then
  uv tool install --force "$REPO_SPEC"
elif command -v pipx >/dev/null 2>&1; then
  pipx install --force "$REPO_SPEC"
elif command -v python3 >/dev/null 2>&1; then
  INSTALL_DIR="${HOME}/.takeover-sim"
  python3 -m venv "$INSTALL_DIR/venv"
  "$INSTALL_DIR/venv/bin/pip" install --upgrade pip >/dev/null
  "$INSTALL_DIR/venv/bin/pip" install --upgrade "$REPO_SPEC"
  mkdir -p "${HOME}/.local/bin"
  ln -sf "$INSTALL_DIR/venv/bin/takeover-sim" "${HOME}/.local/bin/takeover-sim"
  echo "Linked binary to ${HOME}/.local/bin/takeover-sim"
else
  echo "Error: Python 3.11+, pipx, or uv is required." >&2
  exit 1
fi

echo ""
echo "Installed! Launch the Crisis Situation Room anytime with:"
echo "  takeover-sim play"
echo ""
echo "Optional — connect a frontier LLM before launching:"
echo "  export ANTHROPIC_API_KEY=...   # or OPENAI_API_KEY / GEMINI_API_KEY / XAI_API_KEY"
echo "  takeover-sim play"
