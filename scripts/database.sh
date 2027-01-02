#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
umask 077
root="$PWD/.runtime/postgres"
if [[ -n "${DP_TEST_CLUSTER:-}" ]]; then
 [[ "$DP_TEST_CLUSTER" =~ ^/private/tmp/iscpdp-test\.[[:alnum:]]+$ && -d "$DP_TEST_CLUSTER" && -O "$DP_TEST_CLUSTER" ]]
 root="$DP_TEST_CLUSTER"
fi
mkdir -p "$root"
export DP_SOCKET="$root" PGHOST="$root" PGPORT=15432 PGUSER=dp_admin DP_DATABASE=dp_dev PGDATABASE=dp_dev
[[ -z "${DP_TEST_CLUSTER:-}" ]] || export PGPORT=15433
unset PGSERVICE PGSERVICEFILE PGOPTIONS PGHOSTADDR PGPASSWORD
sql(){ psql -X -v ON_ERROR_STOP=1 "$@"; }
case "${1:-start}" in
stop) pg_ctl -D "$root/data" -m fast -w stop; exit;;
psql) shift; exec psql -X -v ON_ERROR_STOP=1 "$@";;
backup) exec pg_dump -Fc -f "$root/dp-$(date +%Y%m%d-%H%M%S).dump";;
start) ;;
*) exit 2;;
esac
if [[ ! -f "$root/data/PG_VERSION" ]];then
 initdb -D "$root/data" -U dp_admin --locale=C -E UTF8 --auth-local=trust --auth-host=scram-sha-256 >/dev/null
fi
pg_ctl -D "$root/data" status >/dev/null || pg_ctl -D "$root/data" -l "$root/server.log" -o "-k '$root' -p $PGPORT -c listen_addresses=127.0.0.1 -c cluster_name=iscp_dp_local" -w start
[[ "$(sql postgres -Atc 'show cluster_name')" == iscp_dp_local ]]
if [[ "$(sql postgres -Atc "select count(*) from pg_database where datname='dp_dev'")" == 0 ]];then
 sql postgres <<'SQL'
CREATE ROLE dp_migrate LOGIN;
CREATE ROLE dp_runtime LOGIN;
CREATE ROLE dp_reader LOGIN;
CREATE DATABASE dp_dev;
REVOKE ALL ON DATABASE dp_dev FROM PUBLIC;
GRANT CONNECT ON DATABASE dp_dev TO dp_migrate,dp_runtime,dp_reader;
SQL
fi
sql -c 'CREATE SCHEMA IF NOT EXISTS dp AUTHORIZATION dp_migrate; GRANT USAGE ON SCHEMA dp TO dp_runtime,dp_reader'
for role in dp_runtime dp_reader;do
 if [[ ! -s "$root/$role.local" ]];then
   openssl rand -hex 24 > "$root/$role.local"
   printf "ALTER ROLE %s PASSWORD '%s';\n" "$role" "$(cat "$root/$role.local")" | sql
 fi
done
(cd backend && .venv/bin/alembic upgrade head)
if [[ "$(sql -Atc "select count(*) from dp.scope")" == 0 ]];then
 { cat <<'SQL'
BEGIN;
INSERT INTO dp.scope VALUES ('T-DEMO','MBG','MBG-DEMO');
INSERT INTO dp.grant_scope SELECT actor,'T-DEMO','MBG','MBG-DEMO',role FROM
(VALUES ('editor','editor'),('editor','reviewer'),('reviewer','reviewer'),('publisher','publisher'),('auditor','auditor')) r(actor,role);
SQL
 for name in t06 t07 t09 t10 sales channel customer demand handover calendar cycle freeze template submission comparison audit quality; do
   cat "scripts/$name-seed.sql"
   echo
 done
 echo COMMIT\;
 } | sql -U dp_migrate
fi
sql -c 'GRANT SELECT ON ALL TABLES IN SCHEMA dp TO dp_reader'
if [[ "$(sql -Atc "select to_regclass('dp.source_registry') is null")" == t ]]; then
 bash scripts/database.sh backup
 sql -f database/migrations/platform/V015__planning_sources.sql
fi
if [[ "$(sql -Atc "select to_regclass('dp.version_header') is null")" == t ]]; then
 bash scripts/database.sh backup
 sql -f database/migrations/platform/V016__version_lines.sql
fi
if [[ "$(sql -Atc "select to_regclass('dp.evidence_set') is null")" == t ]]; then
 bash scripts/database.sh backup
 backend/.venv/bin/python database/migrations/platform/evidence.py
fi
if [[ "$(sql -Atc "select count(*) from information_schema.columns where table_schema='dp' and table_name='revision_path' and column_name='source_row'")" == 0 ]]; then
 sql -f database/migrations/platform/V018__path_provenance.sql
fi
if [[ "$(sql -Atc "select to_regclass('planning.orders_line') is null")" == t ]]; then
 bash scripts/database.sh backup
 sql -f database/migrations/platform/V019__order_shipments.sql
fi
if [[ "$(sql -Atc "select to_regclass('planning.independent_line') is null")" == t ]]; then
 bash scripts/database.sh backup
 sql -f database/migrations/platform/V020__independent_demand.sql
fi
if [[ "$(sql -Atc "select to_regclass('planning.sourcing_line') is null")" == t ]]; then
 bash scripts/database.sh backup
 sql -f database/migrations/platform/V021__sourcing_signals.sql
fi
if [[ "$(sql -Atc "select to_regclass('planning.lifecycle_line') is null")" == t ]]; then
 bash scripts/database.sh backup
 sql -f database/migrations/platform/V022__lifecycle_signals.sql
fi
if [[ "$(sql -Atc "select to_regclass('planning.linkage_line') is null")" == t ]]; then
 bash scripts/database.sh backup
 sql -f database/migrations/platform/V023__transaction_links.sql
fi
if [[ "$(sql -Atc "select to_regclass('planning.cleaning_line') is null")" == t ]]; then
 bash scripts/database.sh backup
 sql -f database/migrations/platform/V024__history_cleaning.sql
fi
if [[ "$(sql -Atc "select to_regclass('planning.ledger_line') is null")" == t ]]; then
 bash scripts/database.sh backup
 sql -f database/migrations/platform/V025__signal_ledger.sql
fi
if [[ "$(sql -Atc "select to_regclass('planning.attainment_line') is null")" == t ]]; then
 bash scripts/database.sh backup
 sql -f database/migrations/platform/V026__customer_attainment.sql
fi
if [[ "$(sql -Atc "select to_regclass('planning.opportunity_line') is null")" == t ]]; then
 bash scripts/database.sh backup
 sql -f database/migrations/platform/V027__crm_opportunity.sql
fi
if [[ "$(sql -Atc "select to_regclass('planning.largebid_line') is null")" == t ]]; then
 bash scripts/database.sh backup
 sql -f database/migrations/platform/V028__large_bid.sql
fi

if [[ "$(sql -Atc "select to_regclass('planning.boxload_line') is null")" == t ]]; then
 bash scripts/database.sh backup
 sql -f database/migrations/platform/V029__box_forecast.sql
fi

if [[ "$(sql -Atc "select to_regclass('planning.largebidload_line') is null")" == t ]]; then
 bash scripts/database.sh backup
 sql -f database/migrations/platform/V030__largebid_factory_load.sql
fi
