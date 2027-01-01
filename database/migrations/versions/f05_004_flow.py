"""Local approval and delivery infrastructure."""
from alembic import op
revision = "f05_004"
down_revision = "f03_003"

def upgrade():
    op.execute("""CREATE TABLE dp.review (
    id uuid PRIMARY KEY, tenant text NOT NULL, bu text NOT NULL, model text NOT NULL,
    editor text NOT NULL, reviewer text, rev bigint NOT NULL DEFAULT 1,
    state text NOT NULL DEFAULT 'submitted' CHECK(state IN ('submitted','approved','published')),
    FOREIGN KEY(tenant,bu,model) REFERENCES dp.scope,
    CHECK(editor<>reviewer),
    CHECK((state='submitted')=(reviewer IS NULL)))""")
    op.execute("""CREATE TABLE dp.delivery (
    event_id uuid NOT NULL REFERENCES dp.review, target text NOT NULL,
    attempt integer NOT NULL DEFAULT 0, lease_until timestamptz, lease_id uuid,
    ack_at timestamptz, PRIMARY KEY(event_id,target))""")
    op.execute("GRANT SELECT, INSERT, UPDATE ON dp.review,dp.delivery TO dp_runtime")

def downgrade():
    op.drop_table("delivery",schema="dp")
    op.drop_table("review",schema="dp")
