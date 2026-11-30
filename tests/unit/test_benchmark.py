"""Synthetic protocol tests; never import held-out questions or gold."""

import hashlib
import json

import pytest

from benchmark.audit import independent_counts, leakage_audit
from benchmark.contracts import COUNTS, Fact, Question, freeze_bundle, validate


@pytest.fixture
def records():
    result = []
    for split, groups in (("development", {"numeric": 12}), ("held-out", COUNTS)):
        for group, count in groups.items():
            for i in range(count):
                key = f"{split}-{group}-{i}"
                result.append(
                    Question(
                        id=key,
                        split=split,
                        family=key,
                        group=group,
                        question=f"Synthetic case {key}?",
                        scope_ids=[split],
                        expected_action="answer",
                        facts=[
                            Fact(
                                key="count",
                                value=1,
                                unit="images",
                                evidence_ids=["synthetic"],
                                independent_check="synthetic test-only recount",
                            )
                        ],
                        forbidden_claims=["causal inference"],
                        scoring_notes="synthetic only",
                        gold_verified=True,
                        execution_check="synthetic test-only tool/schema check",
                    )
                )
    return result


def test_valid_protocol(records):
    validate(records, freeze=True)


@pytest.mark.parametrize(
    "damage", ["count", "id", "text", "family", "scope", "category", "gold", "fact"]
)
def test_invalid_protocol(records, damage):
    if damage == "count":
        records.pop()
    elif damage == "id":
        records[0].id = records[-1].id
    elif damage == "text":
        records[0].question = records[-1].question
    elif damage == "family":
        records[0].family = records[-1].family
    elif damage == "scope":
        records[0].scope_ids = records[-1].scope_ids
    elif damage == "category":
        records[-1].group = "numeric"
    elif damage == "gold":
        records[0].gold_verified = False
    else:
        records[0].facts[0].value = None
    with pytest.raises(ValueError):
        validate(records, freeze=True)


def test_freeze_denies_unreviewed_route(records, tmp_path):
    with pytest.raises(ValueError, match="authorization"):
        freeze_bundle(records, tmp_path / "freeze", route={}, semantic_review="test")
    assert not (tmp_path / "freeze").exists()


def test_freeze_does_not_overwrite(records, tmp_path):
    with pytest.raises(ValueError, match="already exists"):
        freeze_bundle(
            records,
            tmp_path,
            route={"authorized": True, "evidence_sha256": "a" * 64},
            semantic_review="test only",
        )


def corpus(tmp_path, content):
    raw = content.encode()
    (tmp_path / "source.md").write_bytes(raw)
    manifest = {
        "corpus_name": "synthetic",
        "version": 1,
        "evidence_kind": "approved",
        "documents": [
            {
                "key": "test",
                "version": "1",
                "title": "Test",
                "source": "source.md",
                "classification": "approved",
                "content_sha256": hashlib.sha256(raw).hexdigest(),
            }
        ],
    }
    path = tmp_path / "manifest.json"
    path.write_text(json.dumps(manifest))
    return path


def test_leakage_detected_even_renamed(records, tmp_path):
    manifest = corpus(tmp_path, records[-1].question)
    with pytest.raises(ValueError, match="leaked"):
        leakage_audit(records, manifest)


def test_corpus_hashes_verified(records, tmp_path):
    manifest = corpus(tmp_path, "Ordinary source documentation.")
    assert len(leakage_audit(records, manifest)["documents"]) == 1
    (tmp_path / "source.md").write_text("Changed")
    with pytest.raises(ValueError, match="changed"):
        leakage_audit(records, manifest)


def test_independent_recount_and_corruption(tmp_path):
    path = tmp_path / "rows.json"
    data = {
        "inference_runs": [
            {
                "id": "run",
                "status": "succeeded",
                "expected_items": 2,
                "batch_id": "batch",
                "dataset_version_id": "dataset",
            }
        ],
        "image_results": [
            {
                "asset_id": str(i),
                "run_id": "run",
                "batch_id": "batch",
                "dataset_version_id": "dataset",
                "status": "succeeded",
                "detection_count": 1 if i == 0 else 0,
            }
            for i in range(2)
        ],
        "detections": [{"asset_id": "0", "run_id": "run", "ordinal": 0, "class_id": 1}],
    }
    path.write_text(json.dumps(data))
    result = independent_counts(path)
    assert result["prediction_image_ratio"] == 0.5
    assert result["ratio_denominator"] == 2
    assert result["zero_detection_count"] == 1
    data["detections"].append(data["detections"][0])
    path.write_text(json.dumps(data))
    with pytest.raises(ValueError, match="duplicate"):
        independent_counts(path)
