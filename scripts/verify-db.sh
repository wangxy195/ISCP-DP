#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/../backend"
umask 077
root=$(mktemp -d /private/tmp/iscpdp.XXXXXXXX)
export DP_SOCKET="$root" PGHOST="$root" PGPORT=15432 PGUSER=dp_admin
unset PGSERVICE PGSERVICEFILE PGOPTIONS PGHOSTADDR PGPASSWORD
initdb -D "$root/data" -U dp_admin --locale=C -E UTF8 --auth-local=trust --auth-host=reject >/dev/null
pg_ctl -D "$root/data" -l "$root/postgres.log" -o "-k $root -p 15432 -c listen_addresses='' -c cluster_name=iscp_dp_local" -w start
trap 'pg_ctl -D "$root/data" -m fast -w stop' EXIT
sql(){ psql -X -v ON_ERROR_STOP=1 -At "$@"; }
sql postgres -c 'CREATE ROLE dp_migrate LOGIN; CREATE ROLE dp_runtime LOGIN;'
for db in dp_dev dp_test dp_restore;do
 createdb "$db"
 sql "$db" -c "REVOKE ALL ON DATABASE $db FROM PUBLIC; GRANT CONNECT ON DATABASE $db TO dp_migrate,dp_runtime; REVOKE CREATE ON SCHEMA public FROM PUBLIC;"
done
for db in dp_dev dp_test;do
 export DP_DATABASE="$db"
 sql "$db" -c 'CREATE SCHEMA dp AUTHORIZATION dp_migrate; GRANT USAGE ON SCHEMA dp TO dp_runtime;'
 if [[ "$db" == dp_dev ]];then
  .venv/bin/alembic upgrade f02_001
  sql "$db" -U dp_migrate -c "INSERT INTO dp.scope VALUES ('T-DEMO','MBG','MBG-DEMO')"
 fi
 .venv/bin/alembic upgrade head
 test "$(sql "$db" -c 'SELECT version_num FROM dp.alembic_version')" = s02_014
done
if DP_DATABASE=postgres .venv/bin/alembic upgrade head >"$root/refusal.log" 2>&1;then exit 1;fi
grep -q 'DP database target refused' "$root/refusal.log"
test "$(sql dp_dev -U dp_runtime -c 'SELECT rev FROM dp.scope')" = 1
test "$(sql dp_dev -U dp_runtime -c "SELECT has_table_privilege('dp.scope','INSERT')")" = f
pg_dump -Fc dp_dev -f "$root/dev.dump"
pg_restore -e -d dp_restore "$root/dev.dump"
test "$(sql dp_restore -U dp_runtime -c 'SELECT model FROM dp.scope')" = MBG-DEMO
test "$(sql dp_test -c 'SELECT count(*) FROM dp.scope')" = 0
echo "PASS isolated database, migration, restricted role, restore and wrong target"

sql dp_test -U dp_migrate <<'SQL'
INSERT INTO dp.scope VALUES ('T-DEMO','MBG','MBG-DEMO');
INSERT INTO dp.grant_scope SELECT actor,'T-DEMO','MBG','MBG-DEMO',role FROM
(VALUES ('editor','editor'),('editor','reviewer'),('reviewer','reviewer'),('publisher','publisher'),('auditor','auditor')) r(actor,role);
SQL
export DP_ENV=demo DP_DATABASE=dp_test
PYTHONPATH=tests/legacy .venv/bin/python tests/flow_check.py
test "$(sql dp_test -c "SELECT count(*) FROM dp.audit WHERE result='403'")" = 2
sql dp_test -U dp_migrate -f ../scripts/t06-seed.sql
PYTHONPATH=tests/legacy .venv/bin/python tests/t06_read.py
sed "s/'V09'/'T07-TEST'/" ../scripts/t07-seed.sql | sql dp_test -U dp_migrate
PYTHONPATH=tests/legacy .venv/bin/python tests/t07_write.py
sed "s/'V09'/'T08-TEST'/" ../scripts/t07-seed.sql | sql dp_test -U dp_migrate
PYTHONPATH=tests/legacy .venv/bin/python tests/t08_import.py
sql dp_test -U dp_migrate -f ../scripts/t07-seed.sql
sql dp_test -U dp_migrate -f ../scripts/t09-seed.sql
PYTHONPATH=tests/legacy .venv/bin/python tests/t09_review.py
sql dp_test -U dp_migrate -f ../scripts/t10-seed.sql
PYTHONPATH=tests/legacy .venv/bin/python tests/t10_reports.py
PYTHONPATH=tests/legacy .venv/bin/python tests/t11_resolve.py
sql dp_test -U dp_migrate -f ../scripts/sales-seed.sql
sql dp_test -U dp_migrate -f ../scripts/channel-seed.sql
sql dp_test -U dp_migrate -f ../scripts/customer-seed.sql
sql dp_test -U dp_migrate -f ../scripts/demand-seed.sql
sql dp_test -U dp_migrate -f ../scripts/handover-seed.sql
sql dp_test -U dp_migrate -f ../scripts/calendar-seed.sql
if [[ "${DP_CALENDAR_LOAD:-}" == 1 ]]; then
 PYTHONPATH=tests/legacy .venv/bin/python tests/calendar_load.py
 exit 0
fi
sql dp_test -U dp_migrate -f ../scripts/cycle-seed.sql
if [[ "${DP_CYCLE_LOAD:-}" == 1 ]]; then
 PYTHONPATH=tests/legacy .venv/bin/python tests/cycle_load.py
 exit 0
fi
sql dp_test -U dp_migrate -f ../scripts/freeze-seed.sql
if [[ "${DP_FREEZE_LOAD:-}" == 1 ]]; then
 PYTHONPATH=tests/legacy .venv/bin/python tests/freeze_load.py
 exit 0
fi
sql dp_test -U dp_migrate -f ../scripts/template-seed.sql
if [[ "${DP_TEMPLATE_LOAD:-}" == 1 ]]; then
 PYTHONPATH=tests/legacy .venv/bin/python tests/template_load.py
 exit 0
fi
sql dp_test -U dp_migrate -f ../scripts/submission-seed.sql
if [[ "${DP_SUBMISSION_LOAD:-}" == 1 ]]; then
 PYTHONPATH=tests/legacy .venv/bin/python tests/submission_load.py
 exit 0
fi
sql dp_test -U dp_migrate -f ../scripts/comparison-seed.sql
sql dp_test -U dp_migrate -f ../scripts/audit-seed.sql
sql dp_test -U dp_migrate -f ../scripts/quality-seed.sql
if [[ "${DP_QUALITY_LOAD:-}" == 1 ]]; then
 PYTHONPATH=tests/legacy .venv/bin/python tests/quality_load.py
 exit 0
fi
if [[ "${DP_AUDIT_LOAD:-}" == 1 ]]; then
 PYTHONPATH=tests/legacy .venv/bin/python tests/audit_load.py
 exit 0
fi
if [[ "${DP_COMPARISON_LOAD:-}" == 1 ]]; then
 PYTHONPATH=tests/legacy .venv/bin/python tests/comparison_load.py
 exit 0
fi
if [[ "${DP_HANDOVER_LOAD:-}" == 1 ]]; then
 PYTHONPATH=tests/legacy .venv/bin/python tests/handover_load.py
 exit 0
fi
if [[ "${DP_DEMAND_LOAD:-}" == 1 ]]; then
 PYTHONPATH=tests/legacy .venv/bin/python tests/demand_load.py
 exit 0
fi
if [[ "${DP_CUSTOMER_LOAD:-}" == 1 ]]; then
 PYTHONPATH=tests/legacy .venv/bin/python tests/customer_load.py
 exit 0
fi
if [[ "${DP_CHANNEL_LOAD:-}" == 1 ]]; then
 PYTHONPATH=tests/legacy .venv/bin/python tests/channel_load.py
 exit 0
fi
if [[ "${DP_SALES_LOAD:-}" == 1 ]]; then
 PYTHONPATH=tests/legacy .venv/bin/python tests/sales_load.py
 exit 0
fi
PYTHONPATH=tests/legacy .venv/bin/python tests/sales_check.py
PYTHONPATH=tests/legacy .venv/bin/python tests/channel_check.py
PYTHONPATH=tests/legacy .venv/bin/python tests/customer_check.py
PYTHONPATH=tests/legacy .venv/bin/python tests/demand_check.py
PYTHONPATH=tests/legacy .venv/bin/python tests/handover_check.py
PYTHONPATH=tests/legacy .venv/bin/python tests/calendar_check.py
PYTHONPATH=tests/legacy .venv/bin/python tests/cycle_check.py
PYTHONPATH=tests/legacy .venv/bin/python tests/freeze_check.py
PYTHONPATH=tests/legacy .venv/bin/python tests/template_check.py
PYTHONPATH=tests/legacy .venv/bin/python tests/submission_check.py
PYTHONPATH=tests/legacy .venv/bin/python tests/comparison_check.py
PYTHONPATH=tests/legacy .venv/bin/python tests/audit_check.py
PYTHONPATH=tests/legacy .venv/bin/python tests/quality_check.py
if [[ "${DP_SMOKE:-0}" == 1 ]]; then .venv/bin/python ../scripts/smoke.py; fi
if [[ -n "${DP_G1_EVIDENCE:-}" ]]; then
 sql dp_test -c "COPY (SELECT model,actor,action,result,request_id,at_time FROM dp.audit
   WHERE model IN ('P04','MBG-DEMO') AND action LIKE 'DP-01-001.%'
   ORDER BY at_time,request_id) TO STDOUT WITH CSV HEADER" > "$DP_G1_EVIDENCE/audit.csv"
fi

if [[ -n "${DP_SALES_EVIDENCE:-}" ]]; then
 sql dp_test -c "COPY (SELECT model,actor,action,result,request_id,at_time FROM dp.audit
   WHERE action LIKE 'DP-01-002.%' ORDER BY at_time,request_id) TO STDOUT WITH CSV HEADER" > "$DP_SALES_EVIDENCE/audit.csv"
fi

if [[ -n "${DP_CHANNEL_EVIDENCE:-}" ]]; then
 sql dp_test -c "COPY (SELECT model,actor,action,result,request_id,at_time FROM dp.audit
   WHERE action LIKE 'DP-01-003.%' ORDER BY at_time,request_id) TO STDOUT WITH CSV HEADER" > "$DP_CHANNEL_EVIDENCE/audit.csv"
fi
if [[ -n "${DP_CUSTOMER_EVIDENCE:-}" ]]; then
 sql dp_test -c "COPY (SELECT model,actor,action,result,request_id,at_time FROM dp.audit
   WHERE action LIKE 'DP-01-004.%' ORDER BY at_time,request_id) TO STDOUT WITH CSV HEADER" > "$DP_CUSTOMER_EVIDENCE/audit.csv"
fi
if [[ -n "${DP_DEMAND_EVIDENCE:-}" ]]; then
 sql dp_test -c "COPY (SELECT model,actor,action,result,request_id,at_time FROM dp.audit
   WHERE action LIKE 'DP-01-005.%' ORDER BY at_time,request_id) TO STDOUT WITH CSV HEADER" > "$DP_DEMAND_EVIDENCE/audit.csv"
fi
if [[ -n "${DP_HANDOVER_EVIDENCE:-}" ]]; then
 sql dp_test -c "COPY (SELECT model,actor,action,result,request_id,at_time FROM dp.audit
   WHERE action LIKE 'DP-01-009.%' ORDER BY at_time,request_id) TO STDOUT WITH CSV HEADER" > "$DP_HANDOVER_EVIDENCE/audit.csv"
fi
if [[ -n "${DP_CALENDAR_EVIDENCE:-}" ]]; then
 sql dp_test -c "COPY (SELECT model,actor,action,result,request_id,at_time FROM dp.audit
   WHERE action LIKE 'DP-01-012.%' ORDER BY at_time,request_id) TO STDOUT WITH CSV HEADER" > "$DP_CALENDAR_EVIDENCE/audit.csv"
fi
if [[ -n "${DP_CYCLE_EVIDENCE:-}" ]]; then
 sql dp_test -c "COPY (SELECT model,actor,action,result,request_id,at_time FROM dp.audit
   WHERE action LIKE 'DP-01-007.%' ORDER BY at_time,request_id) TO STDOUT WITH CSV HEADER" > "$DP_CYCLE_EVIDENCE/audit.csv"
fi
if [[ -n "${DP_FREEZE_EVIDENCE:-}" ]]; then
 sql dp_test -c "COPY (SELECT model,actor,action,result,request_id,at_time FROM dp.audit
   WHERE action LIKE 'DP-01-008.%' ORDER BY at_time,request_id) TO STDOUT WITH CSV HEADER" > "$DP_FREEZE_EVIDENCE/audit.csv"
fi
if [[ -n "${DP_TEMPLATE_EVIDENCE:-}" ]]; then
 sql dp_test -c "COPY (SELECT model,actor,action,result,request_id,at_time FROM dp.audit
   WHERE action LIKE 'DP-01-013.%' ORDER BY at_time,request_id) TO STDOUT WITH CSV HEADER" > "$DP_TEMPLATE_EVIDENCE/audit.csv"
fi
if [[ -n "${DP_SUBMISSION_EVIDENCE:-}" ]]; then
 sql dp_test -c "COPY (SELECT model,actor,action,result,request_id,at_time FROM dp.audit
   WHERE action LIKE 'DP-01-011.%' ORDER BY at_time,request_id) TO STDOUT WITH CSV HEADER" > "$DP_SUBMISSION_EVIDENCE/audit.csv"
fi
if [[ -n "${DP_COMPARISON_EVIDENCE:-}" ]]; then
 sql dp_test -c "COPY (SELECT model,actor,action,result,request_id,at_time FROM dp.audit
   WHERE action LIKE 'DP-09-001.%' ORDER BY at_time,request_id) TO STDOUT WITH CSV HEADER" > "$DP_COMPARISON_EVIDENCE/audit.csv"
fi
if [[ -n "${DP_AUDIT_EVIDENCE:-}" ]]; then
 sql dp_test -c "COPY (SELECT model,actor,action,result,request_id,at_time FROM dp.audit
   WHERE action LIKE 'DP-09-005.%' ORDER BY at_time,request_id) TO STDOUT WITH CSV HEADER" > "$DP_AUDIT_EVIDENCE/audit.csv"
fi
if [[ -n "${DP_QUALITY_EVIDENCE:-}" ]]; then
 sql dp_test -c "COPY (SELECT model,actor,action,result,request_id,at_time FROM dp.audit
   WHERE action LIKE 'DP-10-005.%' ORDER BY at_time,request_id) TO STDOUT WITH CSV HEADER" > "$DP_QUALITY_EVIDENCE/audit.csv"
fi
