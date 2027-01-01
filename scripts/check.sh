#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
backend/.venv/bin/python scripts/client.py --check
(cd backend && .venv/bin/python -m pytest -q)
(cd frontend && npm run build)
bash scripts/verify-db.sh
