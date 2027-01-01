"""DP-01-001 draft snapshots, preview bindings and replayable revisions."""
from alembic import op
revision = 't07_006'
down_revision = 't06_005'

def upgrade():
    op.execute("""CREATE TABLE dp.mapping_draft (
      id bigint GENERATED ALWAYS AS IDENTITY (START WITH 10001) PRIMARY KEY,
      base_id bigint NOT NULL REFERENCES dp.product_version, code text NOT NULL,
      source_ref text NOT NULL, catalog jsonb NOT NULL, rev bigint NOT NULL CHECK(rev>0),
      state text NOT NULL DEFAULT 'draft', UNIQUE(base_id,code))""")
    op.execute("""CREATE TABLE dp.mapping_revision (
      draft_id bigint REFERENCES dp.mapping_draft, rev bigint NOT NULL,
      paths jsonb NOT NULL, substitutions jsonb NOT NULL, actor text NOT NULL,
      action text NOT NULL, request_id uuid UNIQUE NOT NULL, idem text NOT NULL,
      payload jsonb NOT NULL, created_at timestamptz DEFAULT now(),
      PRIMARY KEY(draft_id,rev), UNIQUE(draft_id,actor,action,idem))""")
    op.execute("""CREATE TABLE dp.mapping_preview (
      token uuid PRIMARY KEY, draft_id bigint REFERENCES dp.mapping_draft,
      actor text NOT NULL, rev bigint NOT NULL, payload jsonb NOT NULL,
      proposed jsonb NOT NULL, expires timestamptz NOT NULL)""")
    op.execute("GRANT SELECT, UPDATE(rev) ON dp.mapping_draft TO dp_runtime")
    op.execute("GRANT SELECT, INSERT ON dp.mapping_revision,dp.mapping_preview TO dp_runtime")

def downgrade():
    for name in ('mapping_preview','mapping_revision','mapping_draft'):
        op.drop_table(name,schema='dp')
