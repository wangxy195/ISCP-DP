"""DP-01-001 P05–08. Append-only receipts, observations and report snapshots."""
from alembic import op

revision = 't10_009'
down_revision = 't09_008'


def upgrade():
    op.execute('ALTER TABLE dp.grant_scope ADD COLUMN quantity boolean NOT NULL DEFAULT false')
    op.execute("""CREATE TABLE dp.fact_snapshot(
        model text REFERENCES dp.mapping_policy, ref text, unit text NOT NULL, facts jsonb NOT NULL,
        PRIMARY KEY(model,ref))""")
    op.execute("""INSERT INTO dp.fact_snapshot SELECT model,'D04','台',facts FROM dp.mapping_policy""")
    op.execute("""CREATE TABLE dp.consumer_receipt(
        event_id uuid, target text, ack_ref uuid UNIQUE NOT NULL DEFAULT gen_random_uuid(),
        PRIMARY KEY(event_id,target), FOREIGN KEY(event_id,target) REFERENCES dp.mapping_outbox)""")
    op.execute("""CREATE TABLE dp.delivery_log(
        event_id uuid, target text, seq int, actor text NOT NULL,
        observed_at timestamptz NOT NULL DEFAULT clock_timestamp(),
        status text NOT NULL CHECK(status IN ('queued','failed','acked','suspended')),
        attempts int NOT NULL, sent_at timestamptz, last_error text, ack_ref uuid REFERENCES dp.consumer_receipt(ack_ref),
        PRIMARY KEY(event_id,target,seq), FOREIGN KEY(event_id,target) REFERENCES dp.mapping_outbox,
        CHECK((status='acked')=(ack_ref IS NOT NULL)))""")
    op.execute("""CREATE TABLE dp.report_snapshot(
        id uuid PRIMARY KEY, actor text NOT NULL, model text NOT NULL, kind text NOT NULL,
        needs_quantity boolean NOT NULL, needs_file boolean NOT NULL, filters jsonb NOT NULL,
        rows jsonb NOT NULL, created_at timestamptz DEFAULT clock_timestamp())""")
    op.execute("""CREATE TABLE dp.report_export(
        id uuid PRIMARY KEY, report_id uuid REFERENCES dp.report_snapshot, fields jsonb NOT NULL,
        checksum text NOT NULL, expires_at timestamptz DEFAULT clock_timestamp()+interval '24 hours')""")
    op.execute("GRANT SELECT ON dp.fact_snapshot TO dp_runtime")
    op.execute("GRANT UPDATE(status) ON dp.mapping_outbox TO dp_runtime")
    op.execute("""GRANT SELECT,INSERT ON dp.consumer_receipt,dp.delivery_log,
                  dp.report_snapshot,dp.report_export TO dp_runtime""")


def downgrade():
    op.execute("REVOKE UPDATE(status) ON dp.mapping_outbox FROM dp_runtime")
    for name in ['report_export','report_snapshot','delivery_log','consumer_receipt','fact_snapshot']:
        op.drop_table(name,schema='dp')
    op.execute('ALTER TABLE dp.grant_scope DROP COLUMN quantity')
