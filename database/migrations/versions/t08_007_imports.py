"""DP-01-001 P03. File staging, validation evidence and atomic receipt."""
from alembic import op
revision='t08_007'
down_revision='t07_006'

def upgrade():
    op.execute("""CREATE TABLE dp.mapping_import(
      id uuid PRIMARY KEY, draft_id bigint NOT NULL REFERENCES dp.mapping_draft,
      actor text NOT NULL, base_rev bigint NOT NULL, source_hash text NOT NULL,
      filename text NOT NULL, raw_data bytea NOT NULL, file_hash text NOT NULL,
      idem text NOT NULL, status text NOT NULL DEFAULT 'RECEIVED'
        CHECK(status IN ('RECEIVED','CHECKING','READY','REJECTED','APPLIED','EXPIRED')),
      created_at timestamptz NOT NULL DEFAULT now(), started timestamptz,
      expires_at timestamptz, report jsonb, digest text, receipt jsonb,
      UNIQUE(draft_id,actor,idem))""")
    op.execute("""CREATE INDEX import_pending ON dp.mapping_import(created_at)
                  WHERE status IN ('RECEIVED','CHECKING')""")
    op.execute("""GRANT SELECT,INSERT,UPDATE(status,started,expires_at,report,digest,receipt)
                  ON dp.mapping_import TO dp_runtime""")

def downgrade():
    op.drop_table('mapping_import',schema='dp')
