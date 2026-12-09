"""Local, single-user intake. The deployment identity supplies the caller scope."""
import hashlib
import json
import os
from uuid import uuid4

import psycopg
from fastapi import APIRouter, HTTPException, Request
from starlette.concurrency import run_in_threadpool
from starlette.formparsers import MultiPartException, MultiPartParser
from starlette.datastructures import UploadFile

from storage.artifacts import begin_writes, store

router = APIRouter()
MIB = 1024 ** 2


class UploadParser(MultiPartParser):
    """Count excess parts without opening temporary files for them."""
    complete = False

    def on_part_begin(self):
        super().on_part_begin()
        self.header_bytes = 0

    def check_header(self, length):
        self.header_bytes += length
        if self.header_bytes > 16384:
            raise MultiPartException("Multipart part headers too large")

    def on_header_field(self, data, start, end):
        self.check_header(end - start)
        super().on_header_field(data, start, end)

    def on_header_value(self, data, start, end):
        self.check_header(end - start)
        super().on_header_value(data, start, end)

    def on_headers_finished(self):
        super().on_headers_finished()
        self.part_bytes = 0
        self.excess = False
        part = self._current_part
        if part.file:
            if part.field_name != "files" or not part.file.filename or "\x00" in part.file.filename:
                raise MultiPartException("Invalid file field or filename")
            if self._current_files > 25:
                self._files_to_close_on_error.pop().close()
                self.excess = True
        elif part.field_name != "defect_type":
            raise MultiPartException("Expected defect_type")

    def on_part_data(self, data, start, end):
        self.part_bytes += end - start
        if self._current_part.file and self.part_bytes > 10 * MIB:
            raise HTTPException(413, "File exceeds 10 MiB")
        if not self.excess:
            super().on_part_data(data, start, end)

    def on_part_end(self):
        if not self.excess:
            super().on_part_end()

    def on_end(self):
        self.complete = True


def register(caller, key, defect, files):
    entries = [(f.filename, hashlib.file_digest(f.file, "sha256").hexdigest()) for f in files]
    fingerprint = hashlib.sha256(json.dumps([defect, entries]).encode()).hexdigest()
    batch = uuid4()
    with psycopg.connect() as db:
        inserted = db.execute("""
            INSERT INTO batches(id,caller,submission_key,fingerprint,defect_type)
            VALUES (%s,%s,%s,%s,%s) ON CONFLICT(caller,submission_key) DO NOTHING RETURNING id
        """, (batch, caller, key, fingerprint, defect)).fetchone()
        if not inserted:
            saved, digest = db.execute("SELECT id,fingerprint FROM batches WHERE caller=%s AND submission_key=%s",
                                       (caller, key)).fetchone()
            if digest != fingerprint:
                raise HTTPException(409, "Key already used with a different submission")
            return {"batch_id": str(saved)}
        begin_writes(db)
        for position, (file, (name, digest)) in enumerate(zip(files, entries)):
            file.file.seek(0)
            original = store(file.file.read())
            db.execute("""
                INSERT INTO batch_items(id,batch_id,position,filename,original,original_sha256)
                VALUES (%s,%s,%s,%s,%s,%s)
            """, (uuid4(), batch, position, name, original, digest))
    return {"batch_id": str(batch)}


@router.post("/api/v1/batches", status_code=202)
async def submit(request: Request):
    keys = request.headers.getlist("idempotency-key")
    if len(keys) != 1 or not keys[0].strip() or len(keys[0]) > 200 or "\x00" in keys[0]:
        raise HTTPException(422, "Supply one submission key of up to 200 characters")
    if request.headers.get("content-type", "").split(";")[0].lower() != "multipart/form-data":
        raise HTTPException(422, "Expected multipart/form-data")

    async def bounded():
        total = 0
        async for chunk in request.stream():
            total += len(chunk)
            if total > 128 * MIB:
                raise HTTPException(413, "Multipart body exceeds 128 MiB")
            yield chunk

    parser = UploadParser(request.headers, bounded(), max_files=float("inf"), max_fields=1, max_part_size=100)
    try:
        form = await parser.parse()
    except MultiPartException as exc:
        raise HTTPException(422, exc.message) from exc
    try:
        if not parser.complete:
            raise HTTPException(422, "Incomplete multipart upload")
        if parser._current_files > 25:
            raise HTTPException(422, {"remove_count": parser._current_files - 25})
        files = form.getlist("files")
        defect = form.get("defect_type")
        if defect not in ("live_knot", "dead_knot") or not files or not all(isinstance(f, UploadFile) for f in files):
            raise HTTPException(422, "Choose one supported defect and 1–25 files")
        return await run_in_threadpool(register, os.environ["VISIONQ_LOCAL_CALLER"], keys[0], defect, files)
    finally:
        # Also close an unfinished final part, which is absent from FormData.
        for stream in parser._files_to_close_on_error:
            stream.close()
