#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
python3 scripts/check_layout.py
python3 scripts/client.py --check
if [[ -x .runtime/jdk/Contents/Home/bin/java ]]; then export JAVA_HOME="$PWD/.runtime/jdk/Contents/Home"; fi
for home in "$PWD"/.runtime/maven/*/libexec; do
 if [[ -d "$home" ]]; then export PATH="$home/bin:$PATH"; fi
done
(cd backend && mvn -B -ntp clean package)
(cd backend && .venv/bin/python -m pytest -q)
(cd frontend && npm run build)
bash scripts/verify-db.sh
