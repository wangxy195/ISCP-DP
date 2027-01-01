"""DP-01-001 G1. Retain scoped resolution evidence and local delivery receipts."""
from alembic import op

revision = 't11_010'
down_revision = 't10_009'


def upgrade():
    op.execute("""CREATE TABLE dp.resolution(
        request_id uuid PRIMARY KEY REFERENCES dp.audit, version_id bigint NOT NULL REFERENCES dp.product_version,
        actor text NOT NULL, batch text, inputs jsonb NOT NULL, result jsonb NOT NULL,
        created_at timestamptz NOT NULL DEFAULT clock_timestamp())""")
    op.execute("""CREATE TABLE dp.plan_receipt(
        model text NOT NULL, batch text NOT NULL, request_id uuid UNIQUE NOT NULL REFERENCES dp.resolution,
        created_at timestamptz NOT NULL DEFAULT clock_timestamp(), PRIMARY KEY(model,batch))""")
    op.execute("GRANT SELECT,INSERT ON dp.resolution,dp.plan_receipt TO dp_runtime")


def downgrade():
    op.drop_table('plan_receipt',schema='dp')
    op.drop_table('resolution',schema='dp')
