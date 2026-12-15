"""Retire conversations and indexed help while preserving inspection data.

Downgrade recreates empty tables. Recover former rows from a pre-upgrade backup.
"""
from alembic import op

revision = "v2_0006"
down_revision = "v2_0005"


def upgrade():
    op.drop_table("messages")
    op.drop_table("conversations")
    op.drop_table("help_passages")
    op.drop_table("help_documents")


def downgrade():
    # Replay the original DDL so the previous schema and indexes match exactly.
    scripts = op.get_context().script
    for previous in ("v2_0004", "v2_0005"):
        scripts.get_revision(previous).module.upgrade()
