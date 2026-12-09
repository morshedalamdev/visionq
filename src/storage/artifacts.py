"""Private flat object store. Writers and orphan collection coordinate through PostgreSQL."""
import os
from pathlib import Path
from uuid import uuid4

import psycopg

ROOT = Path(os.environ.get("VISIONQ_ARTIFACTS", "/var/lib/visionq/artifacts"))
LOCK = 826421109


def begin_writes(db):
    db.execute("SELECT pg_advisory_xact_lock_shared(%s)", (LOCK,))


def store(contents):
    name = str(uuid4())
    with (ROOT / name).open("xb") as stream:
        stream.write(contents)
        stream.flush()
        os.fsync(stream.fileno())
    fd = os.open(ROOT, os.O_RDONLY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)
    return name


def collect():
    with psycopg.connect() as db:
        db.execute("SELECT pg_advisory_xact_lock(%s)", (LOCK,))
        referenced = set()
        for original, overlay in db.execute("SELECT original, outcome->>'overlay' FROM batch_items"):
            referenced.update((original, overlay))
        for path in ROOT.iterdir():
            if path.name not in referenced:
                path.unlink()
