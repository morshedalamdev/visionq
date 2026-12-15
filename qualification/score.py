"""Score local pixel xywh exports. Validate holdout independence before scoring."""
import argparse
import json
import math
import random
from collections import Counter
from pathlib import Path

from fetch import sha


def iou(a, b):
    x, y, w, h = a
    u, v, s, t = b
    area = max(0, min(x+w, u+s)-max(x, u)) * max(0, min(y+h, v+t)-max(y, v))
    return area / (w*h + s*t - area)


def one(row, cls, cutoff):
    refs = [r["xywh"] for r in row["references"] if r["class_id"] == cls]
    pred = [r for r in row["predictions"] if r["class_id"] == cls and r["score"] >= cutoff]
    tp = 0
    for p in sorted(pred, key=lambda b: -b["score"]):
        if refs:
            overlaps = [iou(p["xywh"], r) for r in refs]
            best = max(overlaps)
            if best >= 0.5:
                refs.pop(overlaps.index(best))
                tp += 1
    return tp, len(pred)-tp, len(refs)


def metrics(counts):
    tp, fp, fn = map(sum, zip(*counts))
    return dict(tp=tp, fp=fp, fn=fn, precision=tp/(tp+fp) if tp+fp else None,
                recall=tp/(tp+fn) if tp+fn else None)


def validate(rows, split, development=()):
    if not rows or any((split == "qualification" and not r["piece"]) or not r["reviewed"] or r["split"] != split or
                       r["status"] != "succeeded" for r in rows):
        raise ValueError("Missing review, identity, successful result or correct split")
    for field in ("piece", "sha256"):
        values = {r[field] for r in rows}
        if ((field == "sha256" or split == "qualification") and len(values) != len(rows)
                or (values - {None}).intersection(development)):
            raise ValueError("Duplicate or development overlap")
    groups = Counter()
    for r in rows:
        for b in r["references"] + r["predictions"]:
            x, y, w, h = b["xywh"]
            if (b["class_id"] not in (0, 1) or not all(map(math.isfinite, b["xywh"])) or
                    x < 0 or y < 0 or w <= 0 or h <= 0 or x+w > r["width"] or y+h > r["height"]):
                raise ValueError("Invalid class or geometry")
        if any(not 0 <= p["score"] <= 1 for p in r["predictions"]):
            raise ValueError("Invalid confidence")
        groups[tuple(sorted({b["class_id"] for b in r["references"]}))] += 1
    if split == "qualification" and groups != {(): 50, (0,): 50, (1,): 50}:
        raise ValueError("Require 50 reviewed pieces per group")


def choose(rows, cls):
    # Development only. Maximize F1 over a predeclared grid, prefer higher ties.
    def rank(t):
        m = metrics([one(r, cls, t) for r in rows])
        return (2*m["tp"] / (2*m["tp"]+m["fp"]+m["fn"]), t)
    if not any(b["class_id"] == cls for r in rows for b in r["references"]):
        raise ValueError("Missing validation class")
    return max((n/100 for n in range(1, 100)), key=rank)


def summarize(rows, thresholds):
    per_piece = [[one(r, cls, thresholds[cls]) for cls in (0,1)] for r in rows]
    clean = [i for i, r in enumerate(rows) if not r["references"]]
    def aggregate(ids):
        data = {k: metrics([per_piece[i][j] for i in ids]) for j,k in enumerate(("live","dead"))}
        controls = [i for i in ids if i in clean]
        data["clean"] = dict(total=len(controls),
            any=sum(any(c[1] for c in per_piece[i]) for i in controls),
            per_class=[sum(per_piece[i][j][1] > 0 for i in controls) for j in (0,1)])
        data["clean"]["rate"] = data["clean"]["any"]/len(controls) if controls else None
        return data
    result = aggregate(range(len(rows)))
    rng = random.Random(0)
    samples = [aggregate(rng.choices(range(len(rows)), k=len(rows))) for _ in range(2000)]
    for key, metric in (("live","precision"),("live","recall"),("dead","precision"),
                        ("dead","recall"),("clean","rate")):
        hits = [s[key][metric] for s in samples]
        valid = sorted(n for n in hits if n is not None)
        result[key][metric+"_ci95"] = ([valid[49], valid[1949]] if len(valid) == 2000 else None)
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("stage", choices=("select", "evaluate"))
    parser.add_argument("results", type=Path)
    parser.add_argument("profile", type=Path)
    args = parser.parse_args()
    data = json.loads(args.results.read_text())
    rows = data["images"]
    if args.stage == "select":
        validate(rows, "validation", set(data["training_ids"]))
        profile = dict(checkpoint=data["checkpoint"], preprocessing=data["preprocessing"],
                       validation=sha(args.results), thresholds=[choose(rows,c) for c in (0,1)],
                       development=list(data["training_ids"]) + [r[f] for r in rows for f in ("piece","sha256")])
        with args.profile.open("x") as f:
            json.dump(profile, f, sort_keys=True)
        print(sha(args.profile))
    else:
        profile = json.loads(args.profile.read_text())
        if any(data[k] != profile[k] for k in ("checkpoint","preprocessing")):
            raise ValueError("Candidate mismatch")
        validate(rows, "qualification", set(profile["development"]))
        print(json.dumps(summarize(rows, profile["thresholds"]), indent=2))


if __name__ == "__main__":
    main()
