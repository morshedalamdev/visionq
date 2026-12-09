"""Local text Chat API. The conversation lock orders turns and fences replays."""
import os
import time
from uuid import UUID, uuid4

import psycopg
from fastapi import APIRouter, Header, HTTPException
from psycopg.rows import dict_row
from pydantic import BaseModel, ConfigDict, Field

from chat.adapter import generate
from retrieval import retrieve

router = APIRouter(prefix="/api/v1/conversations")
FIELDS = "id, position, question, outcome, answer, retrieved, sources"


class Message(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    text: str = Field(min_length=1, max_length=2048)


def owned(db, conversation_id, *, lock=False):
    query = "SELECT id FROM conversations WHERE id=%s AND caller=%s"
    if lock:
        query += " FOR UPDATE"
    if not db.execute(query, (conversation_id, os.environ["VISIONQ_LOCAL_CALLER"])).fetchone():
        raise HTTPException(404, "Conversation not found")


@router.post("", status_code=201)
def create():
    conversation_id = uuid4()
    with psycopg.connect() as db:
        db.execute("INSERT INTO conversations VALUES (%s,%s)",
                   (conversation_id, os.environ["VISIONQ_LOCAL_CALLER"]))
    return {"id": conversation_id}


@router.get("/{conversation_id}")
def reopen(conversation_id: UUID):
    with psycopg.connect(row_factory=dict_row) as db:
        owned(db, conversation_id)
        turns = db.execute(f"SELECT {FIELDS} FROM messages WHERE conversation_id=%s ORDER BY position",
                           (conversation_id,)).fetchall()
    return {"id": conversation_id, "turns": turns}


def respond(db, question, history, query):
    # Local routing examples only. Qualified semantic routing belongs to M1.T3.
    if question.casefold() in {"interpret my saved result", "does my uploaded image have a knot?"}:
        return "redirect", "Choose View inspection results to review that image or batch.", [], []
    passages = retrieve(query, db).passages
    evidence = {f"{p.document_id}#{p.section_id}@{p.revision}": p.text for p in passages}
    if not evidence:
        return "abstained", "The approved VisionQ help has insufficient evidence for that question.", [], []
    context = [dict(question=h["question"], answer=h["answer"]) for h in history]
    outcome, answer, sources = generate(question, context, evidence)
    return outcome, answer, list(evidence), sources


@router.post("/{conversation_id}/messages")
def message(conversation_id: UUID, body: Message, idempotency_key: str = Header(min_length=1, max_length=200)):
    start = time.monotonic()
    with psycopg.connect(row_factory=dict_row) as db:
        owned(db, conversation_id, lock=True)
        prior = db.execute(f"SELECT {FIELDS} FROM messages WHERE conversation_id=%s AND retry_key=%s",
                           (conversation_id, idempotency_key)).fetchone()
        if prior:
            if prior["question"] != body.text:
                raise HTTPException(409, "Key already used for different text")
            return prior
        history = db.execute("""
            SELECT position, question, answer, retrieval_query FROM messages
            WHERE conversation_id=%s ORDER BY position DESC LIMIT 2
        """, (conversation_id,)).fetchall()[::-1]
        position = history[-1]["position"] + 1 if history else 1
        query = body.text
        if history and query.casefold() in {"can you repeat that?", "what about that again?"}:
            query = history[-1]["retrieval_query"]
        outcome, answer, refs, sources = respond(db, body.text, history, query)
        return db.execute(f"""
            INSERT INTO messages (conversation_id, position, retry_key, id, question, retrieval_query,
                outcome, answer, retrieved, sources, model_version, prompt_version, elapsed_ms)
            VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,'help-v1',%s) RETURNING {FIELDS}
        """, (conversation_id, position, idempotency_key, uuid4(), body.text, query, outcome, answer,
              refs, sources, os.environ["VISIONQ_GENERATION_VERSION"], int((time.monotonic()-start)*1000))).fetchone()
