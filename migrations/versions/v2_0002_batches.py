"""Register ordered submissions and lease-fenced fixture outcomes."""
from alembic import op

revision = "v2_0002"
down_revision = "v2_0001"


def upgrade():
    op.execute("""
        CREATE TABLE batches (
            id uuid PRIMARY KEY, caller text NOT NULL, submission_key text NOT NULL,
            fingerprint text NOT NULL, defect_type text NOT NULL,
            created_at timestamptz NOT NULL DEFAULT now(), UNIQUE(caller, submission_key)
        );
        CREATE TABLE batch_items (
            id uuid PRIMARY KEY, batch_id uuid NOT NULL REFERENCES batches,
            position int NOT NULL, filename text NOT NULL, original text NOT NULL UNIQUE,
            original_sha256 text NOT NULL, state text NOT NULL DEFAULT 'queued'
                CHECK (state IN ('queued','running','processed','failed')),
            attempts int NOT NULL DEFAULT 0, attempt_id uuid, lease_until timestamptz,
            outcome jsonb, UNIQUE(batch_id, position)
        );
        CREATE INDEX pending_items ON batch_items(state, lease_until)
            WHERE state IN ('queued','running');
    """)


def downgrade():
    op.execute("DROP TABLE batch_items, batches")
