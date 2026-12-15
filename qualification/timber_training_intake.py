"""Build local training metadata from the QA-reviewed ledger and original sidecars."""
import argparse
import csv
import json
from collections import Counter
from pathlib import Path

import intake
from fetch import sha

LEDGER = Path("artifacts/m1t3/kaggle-timber-review.json")
EXPECTED = "0668e2322035a058d711e34315ae001c582f5352999e86897df9187673df1bd8"
HOLDS = {96, 128, 130, 134}


def build(root, destination):
    intake.check(sha(LEDGER) == EXPECTED, "Unexpected ledger")
    intake.DATA = root
    with LEDGER.with_name("metadata.csv").open() as stream:
        metadata = {r["image_name"]: r for r in csv.DictReader(stream)}
    categories = [{"id": 0, "name": "live_knot"}, {"id": 1, "name": "dead_knot"}]
    images, annotations, records = [], [], []
    counts = Counter()
    rows = json.loads(LEDGER.read_text())["proposed_files"]
    for row in rows:
        idx, name = row["index"], row["path"]
        files = {name: sha(root / name)}
        label = Path(name).with_suffix(".txt").as_posix()
        if (root / label).exists():
            files[label] = sha(root / label)
        intake.check(files[name] == row["sha256"] and files.get(label) == row["label_sha256"], name)
        if idx in HOLDS:
            continue
        item = intake.inspect(files, name, metadata)
        boxes = item["boxes"]
        intake.check(boxes == row["boxes"], name)
        intake.check(bool(boxes) or row["label_disposition"] == "No visible knot on reviewed face", name)
        records.append(dict(index=idx, path=name, sha256=files[name], source_split=row["split"],
                            label_sha256=files.get(label), piece_id=None, negative=not boxes,
                            review="QA retained dead knot and original box" if idx == 107 else row["label_disposition"]))
        counts[item["category"]] += 1
        images.append(dict(id=idx, file_name=name, width=item["width"], height=item["height"]))
        for box in boxes:
            x,y,w,h = box["xywh"]
            annotations.append(dict(id=len(annotations)+1, image_id=idx, category_id=box["class_id"],
                                    bbox=[x,y,w,h], area=w*h, iscrowd=0))
    intake.check(len(records) == len({r["sha256"] for r in records}) == 76, "membership")
    destination.mkdir(parents=True, exist_ok=True)
    coco = destination / "train.coco.json"
    coco.write_text(json.dumps(dict(images=images, annotations=annotations, categories=categories), indent=2)+"\n")
    manifest = dict(source="VNWoodKnot publisher v1", ledger_sha256=EXPECTED,
                    purpose="proposed local noncommercial development training", transfer_approved=False,
                    withheld_indices=sorted(HOLDS), categories=categories, image_counts=counts,
                    box_counts=dict(Counter(a["category_id"] for a in annotations)),
                    annotations_sha256=sha(coco), images=records)
    path = destination / "training-manifest.json"
    path.write_text(json.dumps(manifest, indent=2)+"\n")
    print(counts, manifest["box_counts"], sha(coco), sha(path))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    build(args.root, args.destination)
