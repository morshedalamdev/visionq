"""Append-only agent evidence and answer stages."""

from alembic import op

revision = "0009_agent"
down_revision = "0008_detector_evidence"
branch_labels = None
depends_on = None


def upgrade():
    op.execute("""
        CREATE TABLE agent_evidence (
            id uuid PRIMARY KEY,
            payload jsonb NOT NULL,
            sha256 catalog_sha256 NOT NULL,
            created_at timestamptz NOT NULL DEFAULT now()
        );
        CREATE TABLE agent_answer_stages (
            answer_id uuid NOT NULL REFERENCES agent_evidence(id),
            stage text NOT NULL CHECK(stage IN ('original','repair','final')),
            payload jsonb NOT NULL,
            sha256 catalog_sha256 NOT NULL,
            created_at timestamptz NOT NULL DEFAULT now(),
            PRIMARY KEY(answer_id, stage)
        );
        CREATE TRIGGER agent_evidence_immutable BEFORE UPDATE OR DELETE
            ON agent_evidence FOR EACH ROW EXECUTE FUNCTION catalog_reject_mutation();
        CREATE TRIGGER agent_stages_immutable BEFORE UPDATE OR DELETE
            ON agent_answer_stages FOR EACH ROW EXECUTE FUNCTION catalog_reject_mutation();
    """)


def downgrade():
    op.drop_table("agent_answer_stages")
    op.drop_table("agent_evidence")
