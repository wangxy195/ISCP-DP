"""DP-01-004. Explicit customer coverage within a regional grant."""
from alembic import op

revision = 's02_012'
down_revision = 's02_011'


def upgrade():
    op.execute('ALTER TABLE dp.sale_access ADD COLUMN customer_ids text[]')


def downgrade():
    op.execute('ALTER TABLE dp.sale_access DROP COLUMN customer_ids')
