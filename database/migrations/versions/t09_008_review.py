"""DP-01-001 P04: frozen checks, review rounds, publication log and outbox."""
from alembic import op
revision='t09_008'
down_revision='t08_007'

def upgrade():
    op.execute('ALTER TABLE dp.grant_scope ADD COLUMN full_scope boolean NOT NULL DEFAULT true')
    op.execute("""CREATE TABLE dp.mapping_policy(
        model text PRIMARY KEY, tenant text NOT NULL DEFAULT 'T-DEMO', bu text NOT NULL DEFAULT 'MBG',
        generation bigint NOT NULL DEFAULT 1, calendar text, facts jsonb NOT NULL,
        FOREIGN KEY(tenant,bu,model) REFERENCES dp.scope)""")
    op.execute("""CREATE TABLE dp.mapping_check(
        id uuid PRIMARY KEY, draft_id bigint NOT NULL, rev bigint NOT NULL,
        content_hash text NOT NULL, generation bigint NOT NULL, evidence jsonb NOT NULL,
        created_at timestamptz DEFAULT now(), FOREIGN KEY(draft_id,rev) REFERENCES dp.mapping_revision)""")
    op.execute("""CREATE TABLE dp.mapping_task(
        id uuid PRIMARY KEY, draft_id bigint REFERENCES dp.mapping_draft,
        round_no int NOT NULL, task_rev int NOT NULL DEFAULT 1, report_id uuid UNIQUE REFERENCES dp.mapping_check,
        submitter text NOT NULL, submitted_at timestamptz DEFAULT now(), due_at timestamptz NOT NULL, remind_at timestamptz NOT NULL,
        owner_name text, status text NOT NULL, decision text, issue text,
        decided_at timestamptz, UNIQUE(draft_id,round_no), CHECK(owner_name<>submitter))""")
    op.execute("""CREATE UNIQUE INDEX one_mapping_task ON dp.mapping_task(draft_id)
        WHERE status IN ('waiting','claimed','approved')""")
    op.execute("""CREATE TABLE dp.mapping_action(
        request_id uuid PRIMARY KEY, draft_id bigint REFERENCES dp.mapping_draft,
        actor text NOT NULL, action text NOT NULL, idem text NOT NULL, payload jsonb NOT NULL,
        result jsonb NOT NULL, created_at timestamptz DEFAULT now(),
        UNIQUE(draft_id,actor,action,idem))""")
    op.execute("""CREATE TABLE dp.mapping_publication(
        event_id uuid PRIMARY KEY, version_id bigint UNIQUE REFERENCES dp.product_version,
        task_id uuid UNIQUE REFERENCES dp.mapping_task, model text NOT NULL, generation bigint NOT NULL,
        published_by text NOT NULL, published_at timestamptz DEFAULT now(),
        snapshot jsonb NOT NULL, UNIQUE(model,generation))""")
    op.execute("""CREATE TABLE dp.mapping_outbox(
        event_id uuid REFERENCES dp.mapping_publication, target text NOT NULL,
        status text NOT NULL DEFAULT 'pending', PRIMARY KEY(event_id,target))""")
    op.execute("""CREATE TABLE dp.mapping_notice(
        task_id uuid REFERENCES dp.mapping_task, kind text NOT NULL, recipient text NOT NULL,
        created_at timestamptz DEFAULT now(), PRIMARY KEY(task_id,kind,recipient))""")
    op.execute("""GRANT SELECT,INSERT ON dp.mapping_check,dp.mapping_action,dp.mapping_publication,
        dp.mapping_outbox,dp.mapping_notice,dp.product_version,dp.product_path TO dp_runtime""")
    op.execute("GRANT SELECT,INSERT,UPDATE ON dp.mapping_task TO dp_runtime")
    op.execute("GRANT SELECT,UPDATE(generation) ON dp.mapping_policy TO dp_runtime")
    op.execute("GRANT UPDATE(state) ON dp.mapping_draft TO dp_runtime")
    op.execute("GRANT UPDATE(is_current) ON dp.product_version TO dp_runtime")

def downgrade():
    op.execute('ALTER TABLE dp.grant_scope DROP COLUMN full_scope')
    op.execute("REVOKE UPDATE(state) ON dp.mapping_draft FROM dp_runtime")
    op.execute("REVOKE UPDATE(is_current),INSERT ON dp.product_version FROM dp_runtime")
    op.execute("REVOKE INSERT ON dp.product_path FROM dp_runtime")
    for name in ['mapping_notice','mapping_outbox','mapping_publication','mapping_action',
                 'mapping_task','mapping_check','mapping_policy']:
        op.drop_table(name,schema='dp')
