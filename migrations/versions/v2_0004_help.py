"""Index versioned help and select one published revision per document."""
from alembic import op

revision = "v2_0004"
down_revision = "v2_0003"


def upgrade():
    op.execute("""
        CREATE TABLE help_documents (
            document_id text NOT NULL,
            revision text NOT NULL,
            title text NOT NULL,
            digest text NOT NULL,
            active boolean NOT NULL DEFAULT false,
            PRIMARY KEY (document_id, revision)
        );
        CREATE UNIQUE INDEX help_active_revision
            ON help_documents (document_id) WHERE active;
        CREATE TABLE help_passages (
            document_id text NOT NULL,
            revision text NOT NULL,
            section_id text NOT NULL,
            heading text NOT NULL,
            body text NOT NULL,
            search tsvector GENERATED ALWAYS AS (
                setweight(to_tsvector('english', heading), 'A') ||
                setweight(to_tsvector('english', body), 'B')
            ) STORED,
            PRIMARY KEY (document_id, revision, section_id),
            FOREIGN KEY (document_id, revision) REFERENCES help_documents
        );
        CREATE INDEX help_text_search ON help_passages USING gin (search);
    """)


def downgrade():
    op.execute("DROP TABLE help_passages; DROP TABLE help_documents")
