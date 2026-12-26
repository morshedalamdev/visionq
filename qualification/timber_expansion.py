"""Build a local development candidate from pinned VNWoodKnot annotations and review."""
import argparse
import csv
import json
from collections import Counter
from itertools import combinations
from math import sqrt
from pathlib import Path
from zipfile import ZipFile

from PIL import Image, ImageFilter

import intake
from intake import OUT, check, sha
from timber_training_intake import EXPECTED, HOLDS, LEDGER

ARCHIVE = OUT / "VNWoodKnot.zip"
INTAKE = OUT / "intake.jsonl"
CSV = OUT / "metadata.csv"
R1 = OUT / "timber-intake-r1/training-manifest.json"
EXPOSURE = OUT / "timber-reserved-r2/private-exclusions.json"
REVIEW = OUT / "timber-expanded-review/decisions.jsonl"
PINS = {
    ARCHIVE: intake.ARCHIVE,
    INTAKE: "49ba3909b535dd8f2b4cac59183ee1a6928a725c01f70b9c852f09d3ba917502",
    CSV: "6627fcaa09ab3b3a6edf9ef88725a8929bfac6ba9dbb9fa7c6fc12898e5aae2d",
    intake.INVENTORY: "dc9c281e0009cc7d4ce6fd1764beddffe519ed21cede9a42aaa1578559769c80",
    LEDGER: EXPECTED,
    R1: "e5307e8c4de4a4ae253a8f4e10b0a3a38823234c8d7a6f5a905cd2d8f641ba3e",
    EXPOSURE: "7f42eeada6a34a9bd4fbd62b93c3d25fe866b295754963aed088638503d76f73",
}


def dhash(image):
    """Same 64-bit horizontal gradient screen as the pilot."""
    values = image.resize((9, 8), Image.Resampling.LANCZOS).get_flattened_data()
    return sum((values[i] > values[i + 1]) << (i - i // 9) for i in range(71) if i % 9 != 8)


def related_views(archive, rows):
    hashes = {}
    names = {row["path"]: row["group_hint"] for row in rows}
    for row in rows:
        path = row["path"]
        with archive.open("VNWoodKnot/" + path) as stream, Image.open(stream) as image:
            gray = image.convert("L")
            hashes[path] = [dhash(gray)] + [dhash(gray.transpose(op)) for op in Image.Transpose]
    pairs = []
    for a, b in combinations(hashes, 2):
        distance = min((hashes[a][0] ^ view).bit_count() for view in hashes[b])
        same_name = names[a] == names[b]
        if distance <= 8 or same_name:
            pairs.append({"paths": [a, b], "distance": distance, "same_name": same_name})
    return pairs


def detail_score(archive, pairs):
    """Rank potential matches by texture correlation after removing broad lighting."""
    def texture(view):
        blurred = view.filter(ImageFilter.GaussianBlur(3))
        detail = [a - b for a, b in zip(view.tobytes(), blurred.tobytes())]
        norm = sqrt(sum(d * d for d in detail)) or 1
        return [d / norm for d in detail]

    details = {}
    for path in sorted({path for pair in pairs for path in pair["paths"]}):
        with archive.open("VNWoodKnot/" + path) as stream, Image.open(stream) as image:
            small = image.convert("L").resize((48, 48))
            details[path] = [texture(small)] + [texture(small.transpose(op)) for op in Image.Transpose]
    for pair in pairs:
        a, b = pair["paths"]
        pair["texture"] = round(max(sum(x * y for x, y in zip(details[a][0], view)) for view in details[b]), 4)
    pairs.sort(key=lambda p: -p["texture"])


def reconcile(rows, previous, decisions):
    """New screening cannot replace pilot decisions or change source boxes."""
    prior = {item["path"]: item for item in previous["images"]}
    pilot = {item["path"]: item["index"] for item in json.loads(LEDGER.read_text())["proposed_files"]}
    fresh = {item["path"]: item for item in decisions}
    required = {r["path"] for r in rows} - prior.keys()
    check(len(decisions) == len(fresh) and fresh.keys() == required, "incomplete or duplicate review")
    check({pilot[p] for p in pilot.keys() - prior.keys()} == HOLDS, "pilot holds")
    with CSV.open() as file:
        metadata = {m["image_name"]: m for m in csv.DictReader(file)}
    for number, row in enumerate(rows, 1):
        path = row["path"]
        idx = pilot.get(path)
        if path in prior:
            item = prior[path]
            review = dict(decision="retain", reason=item["review"], reviewer="R1 SWE and QA",
                          method="frozen pilot review")
        else:
            item = fresh[path]
            review = {k: item[k] for k in ("decision", "reason", "reviewer", "method")}
            check(review["decision"] in {"retain", "hold"} and
                  all(isinstance(v, str) and v.strip() for v in review.values()), path)
        check(item["sha256"] == row["sha256"], path)
        if idx in HOLDS:
            review = dict(decision="hold", reviewer="R1 SWE and QA", method="specialist review pending",
                          reason="Instance count and box boundary" if idx == 134 else "Fissure class and extent")
            row["additional_screen"] = item
        row.pop("accepted")
        row["intake_flags"] = row.pop("exclusions")
        row["source_split"] = row.pop("split")
        row["metadata_v2"] = metadata.get(Path(path).name)
        status = "reviewed_positive" if row["boxes"] else "reviewed_negative"
        row.update(id=number, pilot_index=idx, review=review, source_group="VNWoodKnot",
                   status="quarantined" if review["decision"] == "hold" else status)


def coco(rows, categories):
    images, annotations = [], []
    for row in rows:
        images.append(dict(id=row["id"], file_name="VNWoodKnot/" + row["path"],
                           width=row["width"], height=row["height"]))
        for box in row["boxes"]:
            x, y, w, h = box["xywh"]
            check(0 <= x < x + w <= row["width"] and 0 <= y < y + h <= row["height"], row["path"])
            annotations.append(dict(id=len(annotations)+1, image_id=row["id"], iscrowd=0,
                                    category_id=box["class_id"], bbox=box["xywh"], area=w * h))
    return dict(categories=categories, images=images, annotations=annotations)


def counts(rows):
    return dict(images=len(rows), by_category=Counter(r["category"] for r in rows),
                by_status=Counter(r["status"] for r in rows),
                clamped_boxes=sum(b["overshoot_px"] > 0 for r in rows for b in r["boxes"]),
                boxes=Counter(b["class_id"] for r in rows for b in r["boxes"]))


def build(destination, review_hash):
    check(destination.resolve().is_relative_to(OUT.absolute()), f"output must stay under {OUT}")
    check(not destination.exists(), "choose a new private output directory")
    pins = {**PINS, REVIEW: review_hash}
    for path, digest in pins.items():
        check(sha(path) == digest, f"changed input {path}")
    rows = [json.loads(line) for line in INTAKE.read_text().splitlines()]
    prior = json.loads(R1.read_text())
    exposure = json.loads(EXPOSURE.read_text())
    check([[r["sha256"], r["pixels"]] for r in rows] == exposure["vn_images"]
          and len(exposure["spruce"]) == 64, "development register mismatch")
    for key in ("sha256", "pixels", "path"):
        check(len({r[key] for r in rows}) == len(rows) == 1515, f"duplicate {key}")
    # The pinned intake already decoded and validated original YOLO geometry.
    # Match every image and annotation back to the independent QA inventory.
    inventory = {p: h for h, _, p in (line.split("\t") for line in intake.INVENTORY.read_text().splitlines())}
    files = {r["path"]: r["sha256"] for r in rows}
    files.update({r["path"][:-4] + ".txt": r["label_sha256"] for r in rows if r["boxes"]})
    inventory.pop("Annotation paper.pdf")
    check(files == inventory, "QA mismatch")
    reconcile(rows, prior, [json.loads(line) for line in REVIEW.read_text().splitlines()])
    with ZipFile(ARCHIVE) as archive:
        pairs = related_views(archive, rows)
        detail_score(archive, pairs)
    held = [r for r in rows if r["status"] == "quarantined"]
    candidate = [r for r in rows if r["status"] != "quarantined"]
    summary = dict(
        source="VNWoodKnot v1, 10.17632/vnst548g5n.1, Vinh Tran, Tan Duy Lam and Tuong Le",
        repository_license="CC BY 4.0 https://creativecommons.org/licenses/by/4.0/",
        rights="Local noncommercial development only under PM-reported restriction. No resale.",
        annotation="v1 YOLO 0 live, 1 dead to COCO pixel xywh, rounding clamped by intake.py",
        provenance="Retrieved 2026-12-07. Publisher splits retained only for provenance. "
                   "Supplementary v2 metadata flags the entire dead-knot class. "
                   "Intake flags describe the original audit. Review status describes local screening only.",
        purpose="Local development candidate only. No split or physical piece IDs verified.",
        training_approved=False, transfer_approved=False, holdouts_clear=False,
        exclude_from_both_cohorts="All VNWoodKnot and all 64 screened Spruce boards and derivatives",
        inputs={str(path): digest for path, digest in pins.items()},
        source_counts=counts(rows), candidate=counts(candidate), quarantine=counts(held),
        distinct_bytes=len(rows), distinct_pixels=len(rows),
        screen="All unordered pairs, minimum dHash over eight views <=8 or repeated basename. "
               "Texture correlation ranks review priority only. Physical identity remains unknown.",
        pair_comparisons=len(rows) * (len(rows) - 1) // 2, pairs_flagged=len(pairs),
        historical_flags=Counter(flag for r in rows for flag in r["intake_flags"]))
    outputs = {"inventory.json": rows, "review-queue.json": held, "related-views.json": pairs,
               "candidate.coco.json": coco(candidate, prior["categories"]), "summary.json": summary}
    destination.mkdir(mode=0o700)
    for name, data in outputs.items():
        (destination / name).write_text(json.dumps(data, indent=2, sort_keys=True) + "\n")
    checksums = destination / "SHA256SUMS"
    checksums.write_text("".join(f"{sha(destination / name)}  {name}\n" for name in sorted(outputs)))
    print(summary["candidate"], summary["quarantine"], sha(checksums))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("review_sha256")
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    build(args.destination, args.review_sha256)
