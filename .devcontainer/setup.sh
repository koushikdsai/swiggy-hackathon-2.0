#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")/.."

python3 -m venv backend/.venv
backend/.venv/bin/pip install --upgrade pip -q
backend/.venv/bin/pip install -r backend/requirements-local.txt -q

(cd frontend && npm install --no-audit --no-fund)
echo "Codespace setup complete."
