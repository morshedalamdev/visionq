"""Offline benchmark checks. Never calls a model, embedding service or database."""

from __future__ import annotations

import hashlib
import json
from collections import Counter
from pathlib import Path

from benchmark.contracts import Question, validate
from retrieval.contracts import CorpusManifest


def read_questions(paths: list[Path]) -> list[Question]:
    return [
        Question.model_validate_json(line)
        for path in paths
        for line in path.read_text().splitlines()
        if line.strip()
    ]


def leakage_audit(records: list[Question], manifest_path: Path) -> dict:
    """Check source paths, pinned bytes and literal question leakage.

    This is not semantic review; legitimate source facts may overlap gold.
    """
    manifest = CorpusManifest.model_validate_json(manifest_path.read_text())
    root = manifest_path.parent.resolve()
    hashes = {}
    for document in manifest.documents:
        source = (root / document.source).resolve()
        if not source.is_relative_to(root):
            raise ValueError("corpus source escapes manifest directory")
        data = source.read_bytes()
        digest = hashlib.sha256(data).hexdigest()
        if not document.content_sha256 or document.content_sha256 != digest:
            raise ValueError("corpus source is not hash-pinned or has changed")
        normalized = " ".join(data.decode().casefold().split())
        if any(" ".join(q.question.casefold().split()) in normalized for q in records):
            raise ValueError("benchmark question text leaked into corpus")
        hashes[document.key] = digest
    return {
        "check": "paths-hashes-literal-questions",
        "documents": hashes,
        "semantic_review": "required separately",
    }


def independent_counts(source: Path) -> dict:
    """Recount raw saved rows without importing production analytics code.

    Valid for a single complete persisted-run export, not arbitrary snapshots.
    Membership is not independently established by image_results alone.
    """
    data = source.read_bytes()
    export = json.loads(data)
    runs = export["inference_runs"]
    if len(runs) != 1 or runs[0]["status"] != "succeeded":
        raise ValueError("requires one completed run")
    run = runs[0]
    rows = export["image_results"]
    ids = [row["asset_id"] for row in rows]
    if len(set(ids)) != len(ids) or len(rows) != run["expected_items"]:
        raise ValueError("duplicate or incomplete image results")
    for row in rows:
        if (
            row["run_id"] != run["id"]
            or row["batch_id"] != run["batch_id"]
            or row["dataset_version_id"] != run["dataset_version_id"]
        ):
            raise ValueError("mixed result scope")
    statuses = Counter(row["status"] for row in rows)
    if set(statuses) - {"succeeded", "failed", "pending", "running"}:
        raise ValueError("unknown image status")
    successful = {row["asset_id"] for row in rows if row["status"] == "succeeded"}
    detections = export["detections"]
    seen = set()
    by_asset = Counter()
    by_class = Counter()
    for box in detections:
        key = (box["asset_id"], box["ordinal"])
        if (
            box["run_id"] != run["id"]
            or box["asset_id"] not in successful
            or key in seen
        ):
            raise ValueError("invalid detection scope or duplicate ordinal")
        seen.add(key)
        by_asset[box["asset_id"]] += 1
        by_class[str(box["class_id"])] += 1
    if any(row["detection_count"] != by_asset[row["asset_id"]] for row in rows):
        raise ValueError("result counts disagree with saved detection rows")
    return {
        "source_sha256": hashlib.sha256(data).hexdigest(),
        "method": "independent raw-row recount v1; no production analytics calls",
        "run_id": run["id"],
        "processed_image_count": len(successful),
        "failed_image_count": statuses["failed"],
        "pending_image_count": statuses["pending"],
        "running_image_count": statuses["running"],
        "predicted_box_count": len(detections),
        "images_with_prediction": len(by_asset),
        "zero_detection_count": len(successful) - len(by_asset),
        "prediction_image_ratio": len(by_asset) / len(successful)
        if successful
        else None,
        "ratio_denominator": len(successful),
        "class_box_counts": dict(sorted(by_class.items())),
        "limitation": "not peer review; batch membership needs a separate export",
    }


def main() -> None:
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("questions", type=Path, nargs="+")
    parser.add_argument("--require-gold", action="store_true")
    parser.add_argument("--corpus", type=Path)
    args = parser.parse_args()
    records = read_questions(args.questions)
    validate(records, freeze=args.require_gold)
    result = {
        "questions": len(records),
        "gold_required": args.require_gold,
        "status": "validated structure only"
        if not args.require_gold
        else "validated gold fields",
    }
    if args.corpus:
        result["leakage"] = leakage_audit(records, args.corpus)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
