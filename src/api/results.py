"""Read committed inspection outcomes and enqueue a retry for one failed item."""
import os
from typing import Literal
from uuid import UUID, uuid4

import psycopg
from fastapi import APIRouter, Header, HTTPException
from fastapi.responses import FileResponse
from psycopg.rows import dict_row

from storage.artifacts import ROOT

router = APIRouter(prefix="/api/v1/batches/{batch_id}")
OWNER = "b.id=i.batch_id AND b.id=%s AND b.caller=%s"


def owner(batch_id):
    return batch_id, os.environ["VISIONQ_LOCAL_CALLER"]


def read_batch(batch_id):
    with psycopg.connect(row_factory=dict_row) as db:
        rows = db.execute(f"""
            SELECT b.defect_type,i.id,i.position,i.filename,i.state,i.attempt_id,i.attempts,
                   i.retry_base,i.outcome
            FROM batches b JOIN batch_items i ON {OWNER} ORDER BY i.position
        """, owner(batch_id)).fetchall()
    if not rows:
        raise HTTPException(404, "Batch not found")
    items = []
    for row in rows:
        outcome = row["outcome"] or {}
        path = f"/api/v1/batches/{batch_id}/items/{row['id']}"
        items.append(dict(id=row["id"], position=row["position"], filename=row["filename"],
                          state=row["state"], attempts=row["attempts"], attempt_id=row["attempt_id"],
                          retrying=row["retry_base"] > 0 and row["state"] in ("queued", "running"),
                          original=path+"/original", overlay=path+"/overlay" if outcome.get("overlay") else None,
                          detections=outcome.get("detections", []), error=outcome.get("error"),
                          can_retry=row["state"] == "failed" and outcome.get("recoverable") is True))
    successes = [i for i in items if i["state"] == "processed"]
    failed = sum(i["state"] == "failed" for i in items)
    finished = len(successes) + failed
    completion = "in_progress"
    if finished == len(items):
        completion = "all_succeeded" if not failed else "all_failed" if not successes else "partial_failure"
    return dict(batch_id=batch_id, defect_type=rows[0]["defect_type"], submitted=len(items),
                finished=finished, processed=len(successes), failed=failed, completion=completion,
                images_with_detections=sum(bool(i["detections"]) for i in successes),
                total_detections=sum(len(i["detections"]) for i in successes), items=items)


@router.get("")
def summary(batch_id: UUID):
    # Include ordered rows from the same statement snapshot as the counts.
    return read_batch(batch_id)


@router.get("/items")
def items(batch_id: UUID):
    return read_batch(batch_id)["items"]


@router.post("/items/{item_id}/retry", status_code=202)
def retry(batch_id: UUID, item_id: UUID, idempotency_key: str = Header(min_length=1, max_length=200)):
    with psycopg.connect(row_factory=dict_row) as db:
        row = db.execute(f"""
            SELECT i.state,i.outcome FROM batch_items i JOIN batches b ON {OWNER}
            WHERE i.id=%s FOR UPDATE OF i
        """, (*owner(batch_id), item_id)).fetchone()
        if not row:
            raise HTTPException(404, "Item not found")
        receipt = db.execute("SELECT attempt_id FROM item_retries WHERE item_id=%s AND submission_key=%s",
                             (item_id, idempotency_key)).fetchone()
        if receipt:
            return dict(**receipt, state="queued")
        if row["state"] != "failed" or not row["outcome"].get("recoverable"):
            raise HTTPException(409, "Only recoverable failures can be retried")
        attempt = uuid4()
        db.execute("INSERT INTO item_retries VALUES (%s,%s,%s)", (item_id, idempotency_key, attempt))
        db.execute("""UPDATE batch_items SET state='queued',outcome=NULL,attempt_id=%s,
                      retry_base=attempts,lease_until=NULL WHERE id=%s""", (attempt, item_id))
        return dict(attempt_id=attempt, state="queued")


@router.get("/items/{item_id}/{kind}")
def artifact(batch_id: UUID, item_id: UUID, kind: Literal["original", "overlay"]):
    with psycopg.connect() as db:
        row = db.execute(f"""
            SELECT i.original,i.outcome->>'overlay' FROM batch_items i JOIN batches b ON {OWNER}
            WHERE i.id=%s
        """, (*owner(batch_id), item_id)).fetchone()
    ref = row and row[0 if kind == "original" else 1]
    if not ref or not (ROOT/ref).is_file():
        raise HTTPException(404, "Artifact unavailable")
    with (ROOT/ref).open("rb") as stream:
        magic = stream.read(8)
    media = "application/octet-stream"
    if magic == b"\x89PNG\r\n\x1a\n":
        media = "image/png"
    elif magic.startswith(b"\xff\xd8\xff"):
        media = "image/jpeg"
    return FileResponse(ROOT/ref, media_type=media, headers={
        "Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff",
        "Content-Security-Policy": "default-src 'none'; sandbox",
        "Content-Disposition": "inline" if media.startswith("image/") else "attachment",
    })
