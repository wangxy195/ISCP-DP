#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
umask 077
export DP_TEST_CLUSTER=$(mktemp -d /private/tmp/iscpdp-test.XXXXXXXX)
export DP_SOCKET="$DP_TEST_CLUSTER" DP_ENV=demo DP_DATABASE=dp_dev
export DP_JAVA_URL=http://127.0.0.1:18084
pids=()
cleanup(){
 for pid in "${pids[@]}"; do kill "$pid" 2>/dev/null || true; done
 wait || true
 if [[ -n "${runtime_jar:-}" ]]; then unlink "$runtime_jar"; fi
 bash scripts/database.sh stop
}
trap cleanup EXIT
bash scripts/database.sh
if [[ -x .runtime/jdk/Contents/Home/bin/java ]]; then export JAVA_HOME="$PWD/.runtime/jdk/Contents/Home"; fi
# A concurrent Maven build can replace the archive while Spring is loading classes.
runtime_jar=$(mktemp "$DP_SOCKET/application.XXXXXXXX")
cp backend/target/dp-0.2.0.jar "$runtime_jar"
DP_DB_PASSWORD="$(cat "$DP_SOCKET/dp_runtime.local")" "${JAVA_HOME:+$JAVA_HOME/bin/}java" -jar "$runtime_jar" --server.port=18084 --dp.reminder.interval-ms=500 --spring.datasource.url=jdbc:postgresql://127.0.0.1:15433/dp_dev &
pids+=($!)
# Run all checks against Spring and PostgreSQL only.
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
for name in ${*:-t06 t07 t08 t09 quality audit sales channel customer demand handover calendar cycle freeze template submission comparison orders independent sourcing lifecycle linkage cleaning ledger attainment opportunity largebid boxload largebidload}; do
 run_browser "$name"
 if [[ "$name" == boxload ]]; then backend/.venv/bin/python -u scripts/check_boxload.py; fi
 if [[ "$name" == largebidload ]]; then backend/.venv/bin/python -u scripts/check_largebidload.py; fi
 if [[ "$name" == largebid ]]; then backend/.venv/bin/python -u scripts/check_largebid.py; fi
 if [[ "$name" == opportunity ]]; then backend/.venv/bin/python -u scripts/check_opportunity.py; fi
 if [[ "$name" == attainment ]]; then backend/.venv/bin/python -u scripts/check_attainment.py; fi
 if [[ "$name" == ledger ]]; then backend/.venv/bin/python -u scripts/check_ledger.py; fi
 if [[ "$name" == cleaning ]]; then backend/.venv/bin/python -u scripts/check_cleaning.py; fi
 if [[ "$name" == linkage ]]; then backend/.venv/bin/python -u scripts/check_linkage.py; fi
 if [[ "$name" == lifecycle ]]; then backend/.venv/bin/python -u scripts/check_lifecycle.py; fi
 if [[ "$name" == sourcing ]]; then backend/.venv/bin/python -u scripts/check_sourcing.py; fi
 if [[ "$name" == independent ]]; then backend/.venv/bin/python -u scripts/check_independent.py; fi
 if [[ "$name" == orders ]]; then backend/.venv/bin/python -u scripts/check_orders.py; fi
 if [[ "$name" == sales ]]; then backend/.venv/bin/python scripts/check_planning_exports.py; fi
done
