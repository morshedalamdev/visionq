"""Read-only VNWoodKnot audit. No training set or qualification split is inferred."""
import csv
import hashlib
import json
import math
import os
from collections import Counter
from pathlib import Path
from zipfile import ZipFile

from PIL import Image
from fetch import sha

DATA = Path(os.environ.get("VISIONQ_DATASETS", "datasets")) / "VNWoodKnot"
OUT = Path("artifacts/m1t3")
INVENTORY = Path("artifacts/dataset-qa/2026-12-07/VNWoodKnot.inventory.tsv")
CLASSES = ("Knot-free Wood", "Live Knot", "Dead Knot")
ARCHIVE = "ae0b6a29c45aa0cc827b93f4b3ebf111d2a8d6160fd5199c09eee9dee3b4e91a"


def check(condition, message):
    if not condition:
        raise ValueError(message)


def compare_files():
    check(sha(INVENTORY) == "dc9c281e0009cc7d4ce6fd1764beddffe519ed21cede9a42aaa1578559769c80", "QA inventory")
    inv = {p: h for h, _, p in (line.split("\t") for line in INVENTORY.read_text().splitlines())}
    local = {p.relative_to(DATA).as_posix(): sha(p) for p in sorted(DATA.rglob("*"))
             if p.is_file() and p.name != ".DS_Store"}
    check(local == inv, "Current extraction differs from QA")
    local.pop("Annotation paper.pdf")
    receipt = json.loads((OUT / "receipt.json").read_text())
    v1 = json.loads((OUT / "v1.json").read_text())[0]
    check(receipt["source"] == "https://data.mendeley.com/datasets/vnst548g5n/1"
          and receipt["download"] == v1["content_details"]["download_url"]
          and receipt["state"] == 1 and receipt["size"] == receipt["total"] == v1["size"]
          and v1["content_details"]["sha256_hash"] == ARCHIVE, "v1 receipt mismatch")
    for item in json.loads((OUT / "v2.json").read_text()):
        check(sha(OUT / item["filename"]) == item["content_details"]["sha256_hash"], item["filename"])
    check(sha(OUT / "VNWoodKnot.zip") == ARCHIVE, "Publisher archive hash")
    members = {}
    with ZipFile(OUT / "VNWoodKnot.zip") as z:
        for entry in z.infolist():
            if entry.is_dir() or entry.filename.startswith("__MACOSX/"):
                continue
            key = entry.filename.removeprefix("VNWoodKnot/")
            if key.endswith(".DS_Store"):
                continue
            check(key not in members, key)
            members[key] = hashlib.sha256(z.read(entry)).hexdigest()
    check(members == local, f"Archive mismatch {len(members)} entries, examples {sorted(set(members)^set(local))[:4]}")
    return local


def inspect(files, path, metadata):
    split, folder, name = path.split("/")
    category = int(folder)
    sidecar = path[:-4] + ".txt"
    with Image.open(DATA / path) as im:
        im.load()
        w, h = im.size
        orientation = im.getexif().get(274, 1)
        check((w, h, orientation) == (1500, 1500, 1), path)
        pixel_sha = hashlib.sha256(im.tobytes()).hexdigest()
    check((sidecar in files) == (category != 0), path)
    boxes = []
    if category:
        for row in (DATA / sidecar).read_text().splitlines():
            label, *values = row.split()
            x, y, bw, bh = map(float, values)
            check(int(label) == category - 1 and all(map(math.isfinite, (x,y,bw,bh))) and bw > 0 and bh > 0, path)
            left, top, right, bottom = (x-bw/2)*w, (y-bh/2)*h, (x+bw/2)*w, (y+bh/2)*h
            outside = max(0, -left, -top, right-w, bottom-h)
            check(outside <= 0.001, path)
            x0, y0 = max(0, left), max(0, top)
            box = [x0, y0, min(w, right)-x0, min(h, bottom)-y0]
            check(box[2] > 0 and box[3] > 0, path)
            boxes.append(dict(class_id=int(label), xywh=box, overshoot_px=outside))
        check(boxes, path)
    meta = metadata.get(name)
    flags = ["piece_identity_unknown"]
    if not meta:
        flags.append("metadata_filename_missing")
    else:
        if meta["subset"] != ("val" if split == "validation" else split):
            flags.append("metadata_split_conflict")
        if meta["wood_type"] != CLASSES[category] or int(meta["number_of_knots"]) != len(boxes):
            flags.append("metadata_label_conflict")
        if meta["annotation_quality_review_status"] != "Passed":
            flags.append("publisher_flag")
    if category == 0:
        flags.append("negative_review_pending")
    if name.lower() in {"img_4654.jpg", "img_3704.jpg"}:
        flags.append("adjudicate_borderline")
    return dict(path=path, sha256=files[path], pixels=pixel_sha, split=split, width=w, height=h,
                orientation=orientation, source_folder=folder, category=CLASSES[category],
                label_sha256=files.get(sidecar), boxes=boxes, piece_id=None, group_hint=name.lower(),
                accepted=False, exclusions=flags)


def main():
    files = compare_files()
    with (OUT / "metadata.csv").open() as f:
        metadata = {r["image_name"]: r for r in csv.DictReader(f)}
    check(len(metadata) == 1515, "Metadata count")
    rows = [inspect(files, p, metadata) for p in sorted(files) if p.endswith(".jpg")]
    check(len(rows) == 1515 and len(files) == 2530, "Unexpected cohort")
    groups = Counter(r["group_hint"] for r in rows)
    for row in rows:
        if groups[row["group_hint"]] > 1:
            row["exclusions"].append("repeated_stem")
    boxes = [b for r in rows for b in r["boxes"]]
    manifest = OUT / "intake.jsonl"
    manifest.write_text("".join(json.dumps(r, sort_keys=True) + "\n" for r in rows))
    summary = dict(doi="10.17632/vnst548g5n.1", archive=ARCHIVE, manifest=sha(manifest),
                   split_counts=Counter(r["split"] for r in rows),
                   categories=Counter(r["category"] for r in rows),
                   boxes=Counter(b["class_id"] for b in boxes),
                   unique_pixels=len(set(r["pixels"] for r in rows)),
                   unique_bytes=len(set(r["sha256"] for r in rows)),
                   clamped=sum(b["overshoot_px"] > 0 for b in boxes),
                   max_overshoot=max(b["overshoot_px"] for b in boxes),
                   reasons=Counter(flag for r in rows for flag in r["exclusions"]),
                   accepted=0, frozen=False, reviewed_controls=0)
    (OUT / "intake.json").write_text(json.dumps(summary, indent=2))
    print(summary)


if __name__ == "__main__":
    main()
