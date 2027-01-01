#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
if [[ -x .runtime/jdk/Contents/Home/bin/java ]]; then export JAVA_HOME="$PWD/.runtime/jdk/Contents/Home"; fi
if [[ -d .runtime/maven ]]; then
 for home in "$PWD"/.runtime/maven/*/libexec; do export PATH="$home/bin:$PATH"; done
fi
bash scripts/database.sh
(cd backend && mvn -B -ntp package)
export DP_SOCKET="$PWD/.runtime/postgres" DP_ENV=demo DP_DATABASE=dp_dev
export DP_JAVA_URL=http://127.0.0.1:18080 DP_RULES_URL=http://127.0.0.1:18081
pids=()
cleanup(){ for pid in "${pids[@]}"; do kill "$pid" 2>/dev/null || true; done; }
trap cleanup EXIT
trap 'exit 0' INT TERM
DP_DB_PASSWORD="$(cat "$DP_SOCKET/dp_runtime.local")" "${JAVA_HOME:+$JAVA_HOME/bin/}java" -jar backend/target/dp-0.2.0.jar &
pids+=($!)
(cd backend && exec .venv/bin/python -m uvicorn app.main:app --host 127.0.0.1 --port 18081) &
pids+=($!)
(cd backend && exec .venv/bin/python -m app.worker) &
pids+=($!)
for url in "$DP_JAVA_URL" "$DP_RULES_URL";do
 for i in {1..60};do
   curl -sf "$url/api/dp/v1/health" >/dev/null && break
   sleep .5
 done
 curl -fsS "$url/api/dp/v1/health"
done
(cd frontend && exec node_modules/.bin/vite --host 127.0.0.1 --port 15173 --strictPort) &
pids+=($!)
while true; do
 for pid in "${pids[@]}"; do kill -0 "$pid" || exit 1; done
 sleep 2
done
