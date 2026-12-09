"""Store owner-scoped conversations and idempotent ordered turns."""
from alembic import op

revision = "v2_0005"
down_revision = "v2_0004"


def upgrade():
    op.execute("""
        CREATE TABLE conversations (id uuid PRIMARY KEY, caller text NOT NULL);
        CREATE TABLE messages (
            conversation_id uuid NOT NULL REFERENCES conversations,
            position integer NOT NULL, retry_key text NOT NULL,
            id uuid NOT NULL UNIQUE, question text NOT NULL, retrieval_query text NOT NULL, outcome text NOT NULL,
            answer text NOT NULL, retrieved text[] NOT NULL, sources text[] NOT NULL,
            model_version text NOT NULL, prompt_version text NOT NULL,
            elapsed_ms integer NOT NULL,
            PRIMARY KEY (conversation_id, position), UNIQUE (conversation_id, retry_key)
        )
    """)


def downgrade():
    op.execute("DROP TABLE messages; DROP TABLE conversations")
