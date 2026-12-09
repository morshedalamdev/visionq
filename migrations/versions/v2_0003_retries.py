"""Remember retry receipts and the start of each operator's lease budget."""
from alembic import op

revision = "v2_0003"
down_revision = "v2_0002"


def upgrade():
    op.execute("""
        ALTER TABLE batch_items ADD COLUMN retry_base int NOT NULL DEFAULT 0;
        CREATE TABLE item_retries (
            item_id uuid NOT NULL REFERENCES batch_items,
            submission_key text NOT NULL, attempt_id uuid NOT NULL UNIQUE,
            PRIMARY KEY(item_id, submission_key)
        )
    """)


def downgrade():
    op.execute("DROP TABLE item_retries; ALTER TABLE batch_items DROP COLUMN retry_base")
