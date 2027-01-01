"""Add revision without invalidating existing scopes."""
from alembic import op
revision = "f02_002"
down_revision = "f02_001"

def upgrade():
    op.execute("ALTER TABLE dp.scope ADD COLUMN rev bigint NOT NULL DEFAULT 1 CHECK (rev>0)")

def downgrade():
    op.drop_column("scope","rev",schema="dp")
