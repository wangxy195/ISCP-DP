#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
umask 077
export DP_TEST_CLUSTER=$(mktemp -d /private/tmp/iscpdp-test.XXXXXXXX)
export DP_SOCKET="$DP_TEST_CLUSTER" DP_ENV=demo DP_DATABASE=dp_dev
export DP_JAVA_URL=http://127.0.0.1:18084 DP_RULES_URL=http://127.0.0.1:18085
pids=()
cleanup(){
 for pid in "${pids[@]}"; do kill "$pid" 2>/dev/null || true; done
 bash scripts/database.sh stop
}
trap cleanup EXIT
bash scripts/database.sh
if [[ -x .runtime/jdk/Contents/Home/bin/java ]]; then export JAVA_HOME="$PWD/.runtime/jdk/Contents/Home"; fi
DP_DB_PASSWORD="$(cat "$DP_SOCKET/dp_runtime.local")" "${JAVA_HOME:+$JAVA_HOME/bin/}java" -jar backend/target/dp-0.2.0.jar --server.port=18084 --dp.rules.port=18085 --spring.datasource.url=jdbc:postgresql://127.0.0.1:15433/dp_dev &
pids+=($!)
# The resolution suite must run with the compatibility server offline.
for i in {1..60}; do
 curl -sf "$DP_JAVA_URL/api/dp/v1/health" >/dev/null && break
 sleep .5
done
(cd backend && PYTHONPATH=. .venv/bin/python tests/t11_resolve.py)
python3 scripts/check_evidence.py
python3 scripts/check_reports.py
if [[ "${1:-}" == t11 ]]; then exit 0; fi
(cd frontend && exec node_modules/.bin/vite --bypass-lock --host 127.0.0.1 --port 15174 --strictPort) &
pids+=($!)
for i in {1..50}; do
 curl -sf http://127.0.0.1:15174/ >/dev/null && break
 sleep .5
done
run_browser(){
 node "scripts/$1-browser.mjs" "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome" "$PWD"/tests/fixtures/DP-01-001
}
remaining=()
for name in ${*:-t06 t07 t08 t09 quality audit sales channel customer demand handover calendar cycle freeze template submission comparison}; do
 case "$name" in
  t06|t07|t08|t09) run_browser "$name" ;;
  *) remaining+=("$name") ;;
 esac
done
if [[ ${#remaining[@]} == 0 ]]; then exit 0; fi
(cd backend && exec .venv/bin/python -m uvicorn app.main:app --host 127.0.0.1 --port 18085) &
pids+=($!)
(cd backend && exec .venv/bin/python -m app.worker) &
pids+=($!)
for i in {1..50};do
 for pid in "${pids[@]}"; do kill -0 "$pid"; done
 if curl -sf "$DP_JAVA_URL/api/dp/v1/health" && curl -sf "$DP_RULES_URL/api/dp/v1/health";then break;fi
 sleep .5
done
for name in "${remaining[@]}"; do
 run_browser "$name"
 if [[ "$name" == sales ]]; then backend/.venv/bin/python scripts/check_planning_exports.py; fi
done
