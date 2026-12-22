#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "$0")/.." && pwd)"

pkill -f "uvicorn app.main:app" >/dev/null 2>&1 || true
pkill -f "vite --host" >/dev/null 2>&1 || true

nohup bash -c "cd '$ROOT_DIR/backend' && .venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8000" > /tmp/cmp-backend.log 2>&1 &
nohup bash -c "cd '$ROOT_DIR/frontend' && npm run dev -- --host 127.0.0.1 --port 5173" > /tmp/cmp-frontend.log 2>&1 &

echo "Campus Meal Pass started:"
echo "  Frontend: http://127.0.0.1:5173 (forwarded privately in Codespaces)"
echo "  Backend : http://127.0.0.1:8000/docs"
