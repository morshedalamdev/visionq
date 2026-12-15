"""Measure one cold and twenty warm detector batches on an approved host."""
import argparse
from collections import Counter
import json
import os
from pathlib import Path
from time import monotonic

from detector import Detector, admitted
from fetch import sha


def batch(detector, files, rows, cls, cutoff):
    begin = monotonic()
    outcomes = []
    for p,r in zip(files,rows,strict=True):
        try:
            boxes = detector.predict(p,r)
            kept = [b for b in boxes if b["class_id"] == cls and b["score"] >= cutoff]
            outcomes.append(dict(id=r["sha256"],retained=kept,status="succeeded"))
        except Exception as exc:
            outcomes.append(dict(id=r["sha256"],failure=str(exc),status="failed"))
    end = monotonic()
    return dict(start=begin,end=end,seconds=end-begin,selection=cls,items=outcomes)


def run(root, mix, checkpoint, profile_file, output):
    manifest = json.loads(mix.read_text())
    profile = json.loads(profile_file.read_text())
    if manifest["profile_sha256"] != sha(profile_file) or any(
        manifest[k] != profile[k] for k in ("checkpoint","preprocessing")
    ):
        raise ValueError("Pinned profile mismatch")
    rows = manifest["images"]
    files = admitted(root, manifest)
    if (Counter(r["group"] for r in rows) != {"live":10,"dead":10,"clean":5}
            or {p.suffix.lower() for p in files}.isdisjoint({".jpg",".jpeg"})
            or ".png" not in {p.suffix.lower() for p in files}
            or not any(max(r["width"],r["height"]) >= 3000 for r in rows)
            or len({r["sha256"] for r in rows}) != 25):
        raise ValueError("Wrong 25-image mix")
    with output.open("x",buffering=1) as out:
        def log(phase, **values):
            print(json.dumps(dict(phase=phase,**values)),file=out)
        log("identity",mix=sha(mix),profile=sha(profile_file),
            files=[dict(id=r["sha256"],width=r["width"],height=r["height"],bytes=p.stat().st_size)
                   for r,p in zip(rows,files,strict=True)])
        start = monotonic()
        detector = Detector(checkpoint, profile["checkpoint"])
        def inspect(cls):
            return batch(detector,files,rows,cls,profile["thresholds"][cls])
        cold = inspect(0)
        log("cold_detector",batch=cold,seconds=cold["end"]-float(os.environ.get("VQ_START", start)))
        log("warmup_detector",batch=inspect(0))
        for i in range(20):
            log("solo_detector",trial=i, batch=inspect(i%2))


if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for field in ("root","mix","checkpoint","profile","output"):
        parser.add_argument(field,type=Path)
    run(*vars(parser.parse_args()).values())
