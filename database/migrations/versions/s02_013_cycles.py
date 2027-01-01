"""DP-01-007. Immutable declaration history per confirmed cycle node."""
from alembic import op

revision = 's02_013'
down_revision = 's02_012'


def upgrade():
    op.execute("""
        CREATE TABLE dp.cycle_entry (
            version_id uuid REFERENCES dp.sale_version(id),
            source_ref text NOT NULL,
            revision integer NOT NULL,
            actor text NOT NULL,
            note text NOT NULL,
            status text NOT NULL CHECK(status IN ('draft','submitted','late')),
            recorded_at timestamptz NOT NULL,
            request_id uuid UNIQUE NOT NULL,
            PRIMARY KEY(version_id,source_ref,revision)
        );
        GRANT SELECT, INSERT ON dp.cycle_entry TO dp_runtime
    """)


def downgrade():
    op.execute('DROP TABLE dp.cycle_entry')
