"""Local DP scopes. Seed data is loaded separately."""
from alembic import op
revision = "f02_001"
down_revision = None

def upgrade():
    op.execute("""CREATE TABLE dp.scope (
      tenant text NOT NULL, bu text NOT NULL, model text NOT NULL,
      PRIMARY KEY(tenant,bu,model),
      CHECK (tenant<>'' AND bu<>'' AND model<>'')
    )""")
    op.execute("GRANT SELECT ON dp.scope TO dp_runtime")

def downgrade():
    op.drop_table("scope",schema="dp")
