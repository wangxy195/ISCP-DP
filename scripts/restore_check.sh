#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
export PGHOST="$PWD/.runtime/postgres" PGUSER=dp_admin PGPORT=15432
unset PGSERVICE PGSERVICEFILE PGOPTIONS PGHOSTADDR PGPASSWORD
[[ "$(psql -XAt -d dp_dev -c 'show cluster_name')" == iscp_dp_local ]]
target="restore_check_$$"
createdb "$target"
trap 'dropdb "$target"' EXIT
pg_dump -Fc dp_dev | pg_restore --exit-on-error -d "$target"
query="select (select count(*) from dp.sale_source),(select count(*) from planning.quality_paths),(select count(*) from dp.product_path),(select count(*) from dp.review),(select count(*) from planning.orders_source),(select count(*) from planning.orders_line),(select count(*) from planning.independent_source),(select count(*) from planning.independent_line),(select count(*) from planning.sourcing_source),(select count(*) from planning.sourcing_path),(select count(*) from planning.sourcing_line),(select count(*) from planning.lifecycle_source),(select count(*) from planning.lifecycle_line),(select count(*) from planning.linkage_source),(select count(*) from planning.linkage_bridge),(select count(*) from planning.linkage_line),(select count(*) from planning.cleaning_source),(select count(*) from planning.cleaning_observation),(select count(*) from planning.cleaning_line),(select count(*) from planning.ledger_source),(select count(*) from planning.ledger_line),(select count(*) from planning.attainment_source),(select count(*) from planning.attainment_period),(select count(*) from planning.attainment_line),(select count(*) from planning.opportunity_source),(select count(*) from planning.opportunity_project),(select count(*) from planning.opportunity_line),(select count(*) from planning.largebid_source),(select count(*) from planning.largebid_project),(select count(*) from planning.largebid_conversion),(select count(*) from planning.largebid_order),(select count(*) from planning.largebid_line),(select count(*) from planning.boxload_source),(select count(*) from planning.boxload_line),(select count(*) from planning.largebidload_source),(select count(*) from planning.largebidload_factory),(select count(*) from planning.largebidload_line)"
test "$(psql -XAt -d dp_dev -c "$query")" = "$(psql -XAt -d "$target" -c "$query")"
echo "PASS restore and row counts"
