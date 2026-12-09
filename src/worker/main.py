"""PostgreSQL lease queue for the local deterministic detector."""
import hashlib
from io import BytesIO
import logging
from time import monotonic, sleep
from uuid import uuid4

import psycopg
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb
from PIL import Image, ImageDraw, ImageOps, UnidentifiedImageError

from storage.artifacts import ROOT, begin_writes, collect, store

LEASE_SECONDS = 30
MAX_ATTEMPTS = 3


def claim():
    with psycopg.connect(row_factory=dict_row) as db:
        db.execute("""
            UPDATE batch_items SET state='failed', lease_until=NULL,
                outcome='{"error":"lease_exhausted","recoverable":true}'
            WHERE state='running' AND lease_until <= now() AND attempts - retry_base >= %s
        """, (MAX_ATTEMPTS,))
        return db.execute("""
            WITH next AS (
                SELECT i.id,b.defect_type FROM batch_items i JOIN batches b ON b.id=i.batch_id
                WHERE i.state='queued' OR (i.state='running' AND i.lease_until <= now() AND i.attempts - i.retry_base < %s)
                ORDER BY b.created_at,i.position FOR UPDATE OF i SKIP LOCKED LIMIT 1
            )
            UPDATE batch_items i SET state='running', attempts=attempts+1, attempt_id=
                CASE WHEN i.state='queued' THEN coalesce(i.attempt_id,%s) ELSE %s END,
                lease_until=clock_timestamp()+make_interval(secs => %s)
            FROM next WHERE i.id=next.id RETURNING i.*,next.defect_type
        """, (MAX_ATTEMPTS, uuid4(), uuid4(), LEASE_SECONDS)).fetchone()


def detect(image, defect):
    # Synthetic color markers are interpreted in oriented original-pixel space.
    marker = image.getpixel((0, 0))
    if marker == (255, 0, 255):
        raise RuntimeError("fixture_failure")
    if marker != (255, 0, 0):
        return []
    w, h = image.size
    return [dict(label=defect, score=1.0, xyxy=[w//4, h//4, max(w//4+1, 3*w//4), max(h//4+1, 3*h//4)])]


def process(item):
    try:
        with Image.open(ROOT / item["original"], formats=("JPEG", "PNG")) as source:
            w, h = source.size
            if max(w, h) > 4096 or w*h > 13_000_000 or getattr(source, "n_frames", 1) != 1:
                return {"error": "unsupported_dimensions_or_animation", "recoverable": False}, None
            image = ImageOps.exif_transpose(source).convert("RGB")
    except (UnidentifiedImageError, OSError, ValueError, SyntaxError, Image.DecompressionBombError):
        return {"error": "unreadable_image", "recoverable": False}, None
    try:
        detections = detect(image, item["defect_type"])
    except RuntimeError:
        return {"error": "fixture_failure", "recoverable": True}, None
    for detection in detections:
        left, top, right, bottom = detection["xyxy"]
        ImageDraw.Draw(image).rectangle((left, top, right-1, bottom-1), outline="yellow")
    output = BytesIO()
    image.save(output, format="PNG")
    return dict(model="fixture-color-v1", width=image.width, height=image.height, detections=detections), output.getvalue()


def publish(item, outcome, overlay):
    with psycopg.connect() as db:
        begin_writes(db)
        current = db.execute("""
            SELECT id FROM batch_items WHERE id=%s AND state='running' AND attempt_id=%s
                AND lease_until > clock_timestamp() FOR UPDATE
        """, (item["id"], item["attempt_id"])).fetchone()
        if not current:
            return False
        if overlay is not None:
            outcome = dict(outcome, overlay=store(overlay), overlay_sha256=hashlib.sha256(overlay).hexdigest())
        updated = db.execute("""
            UPDATE batch_items SET state=%s,outcome=%s,lease_until=NULL
            WHERE id=%s AND lease_until > clock_timestamp()
        """, ("failed" if "error" in outcome else "processed", Jsonb(outcome), item["id"]))
        return updated.rowcount == 1


def main():
    next_cleanup = 0
    while True:
        try:
            if monotonic() >= next_cleanup:
                collect()
                next_cleanup = monotonic() + 60
            item = claim()
            if item:
                publish(item, *process(item))
            else:
                sleep(.5)
        except psycopg.errors.UndefinedTable:
            sleep(2)  # A fresh Compose database awaits its first migration.
        except Exception:
            logging.exception("Worker iteration failed")
            sleep(1)


if __name__ == "__main__":
    main()
