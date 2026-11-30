"""Isolated operational image inspections."""

from alembic import op

revision = "0010_inspections"
down_revision = "0009_agent"
branch_labels = None
depends_on = None


def upgrade():
    op.execute("""
        CREATE TABLE upload_inspections (
            id uuid PRIMARY KEY,
            upload_id uuid NOT NULL REFERENCES image_upload_requests(id),
            model_id uuid NOT NULL REFERENCES models(id),
            status text NOT NULL DEFAULT 'pending'
                CHECK (status IN ('pending', 'running', 'succeeded', 'failed')),
            attempts integer NOT NULL DEFAULT 0 CHECK (attempts >= 0),
            provenance jsonb NOT NULL,
            result jsonb,
            last_error text,
            created_at timestamptz NOT NULL DEFAULT now(),
            finished_at timestamptz,
            UNIQUE(upload_id, model_id),
            CHECK ((status = 'succeeded') = (result IS NOT NULL))
        )
    """)


def downgrade():
    op.drop_table("upload_inspections")
