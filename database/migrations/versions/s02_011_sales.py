"""DP-01-002: local scope, immutable evidence, workflow and delivery history."""
from alembic import op

revision = 's02_011'
down_revision = 't11_010'


def upgrade():
    op.execute("""CREATE TABLE dp.sale_source(
        id text PRIMARY KEY, model text NOT NULL, region text NOT NULL,
        product_id bigint NOT NULL REFERENCES dp.product_version, config jsonb NOT NULL,
        active boolean NOT NULL DEFAULT true, expires timestamptz NOT NULL,
        available timestamptz NOT NULL DEFAULT now())""")
    op.execute("""CREATE TABLE dp.sale_access(
        model text, region text, actor text, metrics boolean DEFAULT true, download boolean DEFAULT false,
        PRIMARY KEY(model,region,actor))""")
    op.execute("""CREATE TABLE dp.sale_version(
        id uuid PRIMARY KEY, model text NOT NULL, region text NOT NULL, source_id text REFERENCES dp.sale_source,
        rev int NOT NULL, state text NOT NULL, doc jsonb NOT NULL, created timestamptz DEFAULT clock_timestamp())""")
    op.execute("""CREATE UNIQUE INDEX sale_candidate ON dp.sale_version(model,region) WHERE state<>'CONFIRMED'""")
    op.execute("""CREATE TABLE dp.sale_check(
        id uuid PRIMARY KEY, version_id uuid REFERENCES dp.sale_version, rev int NOT NULL,
        evidence jsonb NOT NULL, created timestamptz DEFAULT clock_timestamp())""")
    op.execute("""CREATE TABLE dp.sale_action(
        request_id uuid PRIMARY KEY REFERENCES dp.audit, model text, region text, actor text, op text,
        idem text, fingerprint text, version_id uuid REFERENCES dp.sale_version, result jsonb NOT NULL,
        note text, created timestamptz DEFAULT clock_timestamp(), UNIQUE(model,region,actor,idem))""")
    op.execute("""CREATE TABLE dp.sale_event(
        id uuid PRIMARY KEY, version_id uuid UNIQUE REFERENCES dp.sale_version, model text, region text,
        generation int, payload jsonb NOT NULL, created timestamptz DEFAULT clock_timestamp(),
        UNIQUE(model,region,generation))""")
    op.execute("""CREATE TABLE dp.sale_delivery(
        event_id uuid REFERENCES dp.sale_event, target text, seq int, status text,
        created timestamptz DEFAULT clock_timestamp(),PRIMARY KEY(event_id,target,seq))""")
    op.execute("""CREATE TABLE dp.sale_notice(task text, kind text, created timestamptz DEFAULT now(),
        PRIMARY KEY(task,kind))""")
    op.execute("ALTER TABLE dp.report_snapshot ADD COLUMN region text, ADD COLUMN idem text")
    op.execute("""CREATE UNIQUE INDEX report_request_scope ON dp.report_snapshot(model,region,actor,idem)
                WHERE idem IS NOT NULL""")
    op.execute("GRANT SELECT ON dp.sale_source,dp.sale_access TO dp_runtime")
    op.execute("""GRANT SELECT,INSERT ON dp.sale_version,dp.sale_check,dp.sale_action,dp.sale_event,
                  dp.sale_delivery,dp.sale_notice TO dp_runtime""")
    op.execute("GRANT UPDATE(rev,state,doc,source_id) ON dp.sale_version TO dp_runtime")


def downgrade():
    op.execute("ALTER TABLE dp.report_snapshot DROP COLUMN region, DROP COLUMN idem")
    for name in ('notice','delivery','event','action','check','version','access','source'):
        op.drop_table('sale_'+name,schema='dp')
