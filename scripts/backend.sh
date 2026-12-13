#!/usr/bin/env bash
# Run the FastAPI backend on :8000. Usage: scripts/backend.sh [extra uvicorn args]
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
[ -d .venv ] || python3 -m venv .venv
.venv/bin/pip install -q -r requirements.txt
exec .venv/bin/uvicorn backend.app.main:app --port "${BACKEND_PORT:-8000}" "$@"
