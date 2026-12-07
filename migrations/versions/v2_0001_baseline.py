"""Create the model-free development fixture store."""

import sqlalchemy as sa
from alembic import op

revision = "v2_0001"
down_revision = None


def upgrade() -> None:
    op.create_table(
        "dev_fixtures",
        sa.Column("id", sa.Text, primary_key=True),
        sa.Column("label", sa.Text, nullable=False),
    )


def downgrade() -> None:
    op.drop_table("dev_fixtures")
