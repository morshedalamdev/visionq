"""Atomically activate the Markdown revisions listed in the release manifest."""
import hashlib
import re
import tomllib
from pathlib import Path

import psycopg

CORPUS = Path(__file__).resolve().parents[2] / "docs/help"
SLUG = r"[a-z][a-z0-9]*(?:-[a-z0-9]+)*"


def sections(markdown):
    """Read one H1 followed by nonempty H2 sections with explicit stable IDs."""
    title, *parts = re.split(r"^## ", markdown, flags=re.MULTILINE)
    if not re.fullmatch(r"# [^\n]+", title.strip()) or not parts:
        raise ValueError("Expected a document title and at least one section")
    passages = {}
    for part in parts:
        header, _, body = part.partition("\n")
        match = re.fullmatch(rf"(.+) \{{#({SLUG})\}}", header)
        if not match or not body.strip():
            raise ValueError(f"Invalid passage: {header}")
        heading, section_id = match.groups()
        if section_id in passages:
            raise ValueError(f"Duplicate section ID: {section_id}")
        passages[section_id] = (heading, body.strip())
    return title.strip()[2:], passages


def activate(db, root=CORPUS):
    active = tomllib.loads((root / "active.toml").read_text())["active"]
    with db.transaction():
        # Serialize publishers. Readers see one committed corpus in their SELECT.
        db.execute("LOCK TABLE help_documents IN SHARE ROW EXCLUSIVE MODE")
        db.execute("UPDATE help_documents SET active = false WHERE active")
        for document_id, revision in active.items():
            if not re.fullmatch(SLUG, document_id) or not re.fullmatch(r"r[1-9][0-9]*", revision):
                raise ValueError(f"Invalid help reference: {document_id}@{revision}")
            data = (root / "published" / document_id / f"{revision}.md").read_bytes()
            digest = hashlib.sha256(data).hexdigest()
            key = (document_id, revision)
            existing = db.execute("""
                SELECT digest FROM help_documents WHERE document_id=%s AND revision=%s
            """, key).fetchone()
            if existing and existing[0] != digest:
                raise ValueError(f"Changed content requires a new revision: {document_id}@{revision}")
            if not existing:
                title, passages = sections(data.decode("utf-8"))
                db.execute("""
                    INSERT INTO help_documents (document_id, revision, title, digest)
                    VALUES (%s, %s, %s, %s)
                """, (*key, title, digest))
                with db.cursor() as cur:
                    cur.executemany("""
                        INSERT INTO help_passages (document_id, revision, section_id, heading, body)
                        VALUES (%s, %s, %s, %s, %s)
                    """, [(*key, section_id, *text) for section_id, text in passages.items()])
            db.execute("""
                UPDATE help_documents SET active = true WHERE document_id=%s AND revision=%s
            """, key)
    return active


if __name__ == "__main__":
    with psycopg.connect() as connection:
        for doc, rev in activate(connection).items():
            print(f"{doc}@{rev}")
