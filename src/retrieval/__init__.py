"""Published help retrieval for the application API."""
import re
from typing import Literal

import psycopg
from psycopg.rows import class_row
from pydantic import BaseModel


class Passage(BaseModel):
    document_id: str
    revision: str
    section_id: str
    title: str
    heading: str
    text: str


class RetrievalResult(BaseModel):
    outcome: Literal["evidence", "no_evidence"]
    passages: list[Passage]


# These nouns alone identify workspace objects but no help topic.
GENERIC = "VisionQ help image photo picture file batch inspection result workspace"
# Normalize common question forms without dropping unknown subject words.
QUESTION_FORMS = {
    r"\b(?:maximum|max)\b": "limit",
    r"\bhow (?:large|big)\b": "size",
    r"\bhow many\b": "count",
    r"\b(?:please|visionq)\b": " ",
    r"\b(?:tell me|explain|what does|what is meant by)\b": " ",
    r"\b(?:photos?|pictures?)\b": "image",
    r"\bsingle\b": "individual",
    r"\bphotograph(?:ing)?\b": "capture",
    r"\b(?:what(?:'s| is) the )?difference between\b": " ",
    r"\b(?:retried|retries|retrying)\b": "retry",
    r"\bjpg\b": "JPEG",
}


def retrieve(question: str, db: psycopg.Connection | None = None) -> RetrievalResult:
    """Return up to three ranked, revision-pinned passages for a plain-text question."""
    if db is None:
        with psycopg.connect() as connection:
            return retrieve(question, connection)

    terms = question.casefold()
    for pattern, replacement in QUESTION_FORMS.items():
        terms = re.sub(pattern, replacement, terms)
    with db.cursor(row_factory=class_row(Passage)) as cur:
        cur.execute("""
            WITH request AS (
                SELECT plainto_tsquery('english', %(terms)s) AS query,
                       tsvector_to_array(to_tsvector('english', %(terms)s)) AS words
            )
            SELECT p.document_id, p.revision, p.section_id, d.title, p.heading, p.body AS text
            FROM help_passages p JOIN help_documents d USING (document_id, revision)
            CROSS JOIN request
            WHERE d.active AND p.search @@ request.query
              AND NOT (request.words <@ tsvector_to_array(to_tsvector('english', %(generic)s)))
            ORDER BY ts_rank_cd(p.search, request.query) DESC, p.document_id, p.section_id
            LIMIT 3
        """, {"terms": terms, "generic": GENERIC})
        passages = cur.fetchall()
    return RetrievalResult(outcome="evidence" if passages else "no_evidence", passages=passages)
