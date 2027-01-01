"""DP-01-001 released product snapshots and time-dependent leaf paths."""
from alembic import op
revision = 't06_005'
down_revision = 'f05_004'

def upgrade():
    op.execute("""CREATE TABLE dp.product_version (
      id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
      tenant text NOT NULL, bu text NOT NULL, model text NOT NULL,
      version_code text NOT NULL, snapshot_id text NOT NULL,
      window_from date NOT NULL, window_to date NOT NULL, is_current boolean NOT NULL,
      CHECK (window_from < window_to),
      UNIQUE (tenant,bu,model,version_code),
      FOREIGN KEY (tenant,bu,model) REFERENCES dp.scope)""")
    op.execute("""CREATE UNIQUE INDEX product_current ON dp.product_version
      (tenant,bu,model) WHERE is_current""")
    op.execute("""CREATE TABLE dp.product_path (
      version_id bigint REFERENCES dp.product_version,
      sku text NOT NULL, family text NOT NULL, model_code text NOT NULL, mtm text NOT NULL,
      valid_from date NOT NULL, valid_to date NOT NULL, in_scope boolean NOT NULL,
      color text, memory text, storage text,
      PRIMARY KEY (version_id,sku,valid_from), CHECK(valid_from<valid_to))""")
    op.execute("GRANT SELECT ON dp.product_path, dp.product_version TO dp_runtime")

def downgrade():
    op.drop_table('product_path', schema='dp')
    op.drop_table('product_version', schema='dp')
