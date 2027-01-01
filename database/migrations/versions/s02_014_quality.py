"""DP-10-005. One open shared-master ticket per problem and window."""
from alembic import op

revision = 's02_014'
down_revision = 's02_013'


def upgrade():
    op.execute("""
        CREATE TABLE dp.master_ticket (
            id uuid PRIMARY KEY, model text NOT NULL, region text NOT NULL,
            issue_key text NOT NULL, owner_code text NOT NULL,
            prior_id uuid REFERENCES dp.master_ticket, opened timestamptz NOT NULL DEFAULT clock_timestamp(),
            last_seen timestamptz NOT NULL DEFAULT clock_timestamp(), closed timestamptz
        );
        CREATE UNIQUE INDEX master_open ON dp.master_ticket(model,region,issue_key) WHERE closed IS NULL;
        CREATE TABLE dp.master_observation (
            ticket_id uuid REFERENCES dp.master_ticket,
            check_id uuid REFERENCES dp.sale_check DEFERRABLE INITIALLY DEFERRED,
            outcome text NOT NULL CHECK(outcome IN ('OPEN','RETEST_OK')),
            observed timestamptz NOT NULL DEFAULT clock_timestamp(),
            PRIMARY KEY(ticket_id,check_id)
        );
        GRANT SELECT, INSERT ON dp.master_ticket,dp.master_observation TO dp_runtime;
        GRANT UPDATE(last_seen,closed) ON dp.master_ticket TO dp_runtime
    """)


def downgrade():
    op.execute('DROP TABLE dp.master_observation,dp.master_ticket')
