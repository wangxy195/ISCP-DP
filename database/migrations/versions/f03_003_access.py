"""Scoped demo principals and append-only audit."""
from alembic import op
revision = "f03_003"
down_revision = "f02_002"

def upgrade():
    op.execute("""CREATE TABLE dp.grant_scope (
    actor text NOT NULL, tenant text NOT NULL, bu text NOT NULL, model text NOT NULL,
    role text NOT NULL CHECK(role IN ('editor','reviewer','publisher','auditor')),
    PRIMARY KEY(actor,tenant,bu,model,role),
    FOREIGN KEY(tenant,bu,model) REFERENCES dp.scope)""")
    op.execute("""CREATE TABLE dp.audit (
    request_id uuid PRIMARY KEY, actor text NOT NULL, model text NOT NULL,
    action text NOT NULL, result text NOT NULL, at_time timestamptz DEFAULT now())""")
    op.execute("GRANT SELECT ON dp.grant_scope TO dp_runtime")
    op.execute("GRANT INSERT ON dp.audit TO dp_runtime")

def downgrade():
    op.drop_table("audit",schema="dp")
    op.drop_table("grant_scope",schema="dp")
