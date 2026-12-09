"""Run inside the isolated workspace container against the submitted synthetic batches."""
import hashlib
import json
import os
import signal
import sys
import time
from pathlib import Path

import psycopg
from psycopg.rows import dict_row

from storage.artifacts import ROOT
from worker.main import claim, publish

phase, batch, race = sys.argv[1:]
receipt = Path("/tmp/m2t2-interrupted.json")
if phase == "interrupt":
    with psycopg.connect() as db:
        assert db.execute("SELECT count(*) FROM batches").fetchone() == (2,)
        assert db.execute("SELECT count(*) FROM batch_items").fetchone() == (4,)
        originals = {r[0] for r in db.execute("SELECT original FROM batch_items")}
        assert originals == {p.name for p in ROOT.iterdir()}
        for id_, names in [(batch, ["positive.png","failure.png","empty.jpg"]), (race, ["empty.jpg"])]:
            rows = db.execute("SELECT filename FROM batch_items WHERE batch_id=%s ORDER BY position", (id_,))
            assert [r[0] for r in rows] == names
    child = os.fork()
    if child == 0:
        job = claim()
        assert str(job["batch_id"]) == batch and job["position"] == 0
        receipt.write_text(json.dumps({k:str(job[k]) for k in ("id","attempt_id")}))
        os.kill(os.getpid(), signal.SIGKILL)
    _, status = os.waitpid(child, 0)
    assert os.WIFSIGNALED(status) and os.WTERMSIG(status) == signal.SIGKILL
    print("Durable ordered rows verified. Interrupted committed claim", receipt.read_text())
elif phase == "verify":
    stale = json.loads(receipt.read_text())
    for _ in range(100):
        with psycopg.connect(row_factory=dict_row) as db:
            rows = db.execute("SELECT * FROM batch_items WHERE batch_id=%s ORDER BY position", (batch,)).fetchall()
        if all(r["state"] in ("failed","processed") for r in rows):
            break
        time.sleep(.5)
    assert [r["state"] for r in rows] == ["processed","failed","processed"], rows
    assert [r["attempts"] for r in rows] == [2,1,1]
    assert str(rows[0]["attempt_id"]) != stale["attempt_id"]
    assert not publish(stale, {"error":"late"}, b"late")
    with psycopg.connect(row_factory=dict_row) as db:
        assert db.execute("SELECT * FROM batch_items WHERE batch_id=%s ORDER BY position", (batch,)).fetchall() == rows
    positive, failed, empty = [r["outcome"] for r in rows]
    assert positive["detections"] == [dict(label="live_knot",score=1.0,xyxy=[4,3,12,9])]
    assert empty["detections"] == [] and failed["error"] == "fixture_failure"
    for r in rows:
        assert hashlib.sha256((ROOT/r["original"]).read_bytes()).hexdigest() == r["original_sha256"]
    for result in (positive, empty):
        assert hashlib.sha256((ROOT/result["overlay"]).read_bytes()).hexdigest() == result["overlay_sha256"]
    print("Stale write rejected. Original and overlay checksums verified.")
    for r in rows:
        print(r["filename"], r["attempts"], r["state"], r["outcome"])
