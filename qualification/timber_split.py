"""Local RF-DETR pilot intake. All paths are relative to the supplied private root."""
import argparse
from collections import Counter
import hashlib
import json
import math
from pathlib import Path
import re

from PIL import Image

TRAIN_MANIFEST = "e5307e8c4de4a4ae253a8f4e10b0a3a38823234c8d7a6f5a905cd2d8f641ba3e"
TRAIN_COCO = "223991f916ac42afe34a039754dc69078bb9235ee08283eb14213327072f794b"
MIX = {"live_only": 6, "dead_only": 5, "knot_free": 5}
CATEGORIES = [{"id": 0, "name": "live_knot"}, {"id": 1, "name": "dead_knot"}]
USE = "noncommercial RF-DETR Nano pilot validation"
LOCATION = "private Kaggle Free notebook"
# This canonical inventory pins the reviewed boxes, image identities and digests of
# the attribution and the PM-authorized reservation. The caller cannot replace it.
RESERVED_INVENTORY = "27a2b6bc99ad1ce62be8d317eccd332e9aa03b6497429d5c32a90772e1c6e442"
RESERVED_TRAIN_IMAGES = "8f5258dbce34c19673893a108af94c71f7ce7dcb50cc8195bf9679d0a45da2ee"


def require(ok, message):
    if not ok:
        raise ValueError(message)


def load(path):
    return json.loads(path.read_text())


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def member(root, name):
    require(isinstance(name, str) and name.strip() and not Path(name).is_absolute(), "relative path required")
    path = (root / name).resolve()
    require(path.is_relative_to(root.resolve()) and path.is_file(), f"missing or external file {name}")
    return path


def training(metadata, images):
    manifest = metadata / "training-manifest.json"
    coco = metadata / "train.coco.json"
    require(sha(manifest) == TRAIN_MANIFEST and sha(coco) == TRAIN_COCO, "training freeze mismatch")
    records, data = load(manifest)["images"], load(coco)
    by_id = {r["index"]: r for r in records}
    require(len(by_id) == len(data["images"]) == 76 and data["categories"] == CATEGORIES, "training membership")
    positives = {a["image_id"] for a in data["annotations"]}
    for image in data["images"]:
        r = by_id[image["id"]]
        require(image["file_name"] == r["path"] and sha(member(images, r["path"])) == r["sha256"], "training bytes")
        require(r["source_split"] == r["path"].split("/")[0] and r["negative"] == (image["id"] not in positives), "training labels")
    require(107 in positives and not ({96, 128, 130, 134} & by_id.keys()), "adjudication mismatch")
    return {r["sha256"] for r in records}


def identity(value):
    return value.strip().casefold() if isinstance(value, str) else ""


def check_board(row, root, train_hashes, *, prospective=False):
    for key in ("piece_id", "capture_id", "owner", "source", "source_id", "reviewer"):
        require(identity(row.get(key)), f"missing {key}")
    provenance = re.sub(r"[^a-z0-9]", "", identity(row["source"]) + identity(row["source_id"]))
    require(all(token not in provenance for token in ("vnwoodknot", "vnst548g5n")), "overlapping source")
    require(row["independent_source"] is True, "source unconfirmed")
    if prospective:
        require(row["holdouts_clear"] is False and "custodian_evidence" not in row, "mixed cohort evidence")
        proof = "reservation_evidence"
    else:
        require(row["holdouts_clear"] is True and identity(row.get("custodian"))
                and "reservation_evidence" not in row, "cohort unconfirmed")
        proof = "custodian_evidence"
    require(row["permission_granted"] is True and row["use"] == USE and row["location"] == LOCATION, "permission scope")
    for key in ("source_evidence", "permission_evidence", proof):
        ref = row[key]
        require(sha(member(root, ref["path"])) == ref["sha256"], f"{key} mismatch")
    image = member(root, row["image"])
    require(sha(image) == row["sha256"] and row["sha256"] not in train_hashes, "duplicate training image or incorrect digest")
    with Image.open(image) as im:
        require(im.format in ("JPEG", "PNG") and im.getexif().get(274, 1) == 1, "image format or orientation")
        im.load()
        width, height = im.size
    require(row["reviewed"] is True and isinstance(row["boxes"], list), "review incomplete")
    classes = set()
    for box in row["boxes"]:
        cls = box["class_id"]
        require(type(cls) is int and cls in (0, 1), "invalid class")
        x, y, w, h = box["xywh"]
        require(all(type(v) in (float, int) and math.isfinite(v) for v in (x,y,w,h))
                and min(x,y) >= 0 and min(w,h) > 0 and x+w <= width and y+h <= height, "invalid box")
        classes.add(cls)
    group = row["group"]
    require(group in MIX and classes == {"live_only": {0}, "dead_only": {1}, "knot_free": set()}[group], "group/boxes mismatch")
    require(row["reviewed_knot_free"] is (group == "knot_free"), "negative review mismatch")
    return width, height


def assess(inventory, root, train_hashes, *, synthetic_test=False):
    kind = "synthetic" if synthetic_test else "real"
    require(inventory["kind"] == kind and isinstance(inventory["boards"], list), "inventory kind")
    boards = inventory["boards"]
    admission = inventory.get("admission", "compared")
    require(admission in ("compared", "prospective"), "unknown admission method")
    prospective = admission == "prospective"
    if prospective:
        frozen = json.dumps(inventory, sort_keys=True, separators=(",", ":"), allow_nan=False)
        require(not synthetic_test and hashlib.sha256(frozen.encode()).hexdigest() == RESERVED_INVENTORY,
                "outside the approved pilot reservation")
        membership = hashlib.sha256("".join(sorted(train_hashes)).encode()).hexdigest()
        require(len(train_hashes) == 76 and membership == RESERVED_TRAIN_IMAGES, "frozen training set required")
    keys = ("sha256", "piece_id", "capture_id")
    duplicates = {k: Counter(identity(r.get(k)) for r in boards) for k in keys}
    counts = dict.fromkeys(MIX, 0)
    errors, images, annotations = [], [], []
    for idx, row in enumerate(boards, 1):
        try:
            require(row["kind"] == kind, "row kind")
            for k in keys:
                require(duplicates[k][identity(row.get(k))] == 1, f"duplicate {k}")
            width, height = check_board(row, root, train_hashes, prospective=prospective)
        except (KeyError, TypeError, ValueError, OSError) as exc:
            errors.append(f"row {idx}: {exc}")
            continue
        counts[row["group"]] += 1
        images.append(dict(id=idx, file_name=row["image"], width=width, height=height))
        for box in row["boxes"]:
            bbox = box["xywh"]
            annotations.append(dict(id=len(annotations)+1, image_id=idx, bbox=bbox, category_id=box["class_id"],
                                    area=bbox[2]*bbox[3], iscrowd=0))
    ready = counts == MIX and not errors
    return dict(kind=kind, ready=ready, admission=admission,
                eligible=counts, missing={g:max(0,n-counts[g]) for g,n in MIX.items()},
                errors=errors), dict(images=images, annotations=annotations, categories=CATEGORIES)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("metadata", type=Path)
    parser.add_argument("training_images", type=Path)
    parser.add_argument("inventory", type=Path, nargs="?")
    args = parser.parse_args()
    hashes = training(args.metadata, args.training_images)
    if args.inventory:
        result, _ = assess(load(args.inventory), args.inventory.parent, hashes)
        print(json.dumps(result, indent=2))
        raise SystemExit(0 if result["ready"] else 2)
    print(f"Verified {len(hashes)} frozen training images and COCO annotations")
