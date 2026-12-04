#!/usr/bin/env bash
# Run the Streamlit app on :8501. Usage: scripts/run.sh [extra streamlit args]
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
[ -d .venv ] || python3 -m venv .venv
.venv/bin/pip install -q -r requirements.txt
cd frontend  # Streamlit reads .streamlit/config.toml from here
exec ../.venv/bin/streamlit run app.py --server.port "${STREAMLIT_PORT:-8501}" "$@"
