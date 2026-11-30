"""Benchmark contracts and fail-closed freeze validation."""

from __future__ import annotations

import hashlib
import json
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class Fact(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    key: str
    value: str | int | float | bool | None = None
    unit: str
    absolute_tolerance: float = Field(default=0, ge=0)
    evidence_ids: list[str] = Field(min_length=1)
    independent_check: str | None = None


class Question(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: str
    split: Literal["development", "held-out"]
    family: str
    group: Literal[
        "numeric", "comparison", "provenance_quality", "document", "unsupported"
    ]
    question: str
    scope_ids: list[str]
    expected_action: Literal["answer", "partial", "clarify", "abstain"]
    facts: list[Fact]
    forbidden_claims: list[str]
    scoring_notes: str
    gold_verified: bool = False
    execution_check: str | None = None


COUNTS = {
    "numeric": 12,
    "comparison": 8,
    "provenance_quality": 8,
    "document": 8,
    "unsupported": 12,
}


def validate(records: list[Question], *, freeze: bool = False) -> None:
    if Counter(q.split for q in records) != {"development": 12, "held-out": 48}:
        raise ValueError("requires exactly 12 development and 48 held-out questions")
    if len({q.id for q in records}) != 60:
        raise ValueError("duplicate question ID")
    if len({q.question.casefold().strip() for q in records}) != 60:
        raise ValueError("duplicate question text")
    dev = [q for q in records if q.split == "development"]
    test = [q for q in records if q.split == "held-out"]
    if Counter(q.group for q in test) != COUNTS:
        raise ValueError("held-out category counts differ from protocol")
    if {q.family for q in dev} & {q.family for q in test}:
        raise ValueError("semantic-family crossing")
    if {s for q in dev for s in q.scope_ids} & {s for q in test for s in q.scope_ids}:
        raise ValueError("data-scope crossing")
    if freeze:
        for q in records:
            if not q.execution_check:
                raise ValueError(f"unverified executable scope: {q.id}")
            if not q.gold_verified or not q.scope_ids:
                raise ValueError(f"unverified gold or unbound scope: {q.id}")
            if q.expected_action in {"answer", "partial"} and not q.facts:
                raise ValueError(f"answerable question without facts: {q.id}")
            for fact in q.facts:
                if fact.value is None or not fact.independent_check:
                    raise ValueError(f"unverified fact: {q.id}/{fact.key}")


def freeze_bundle(
    records: list[Question], target: Path, *, route: dict, semantic_review: str
):
    validate(records, freeze=True)
    if not route.get("authorized") or not route.get("evidence_sha256"):
        raise ValueError("execution route has no verified authorization evidence")
    if not semantic_review.strip():
        raise ValueError("semantic review missing")
    if target.exists():
        raise ValueError("freeze destination already exists")
    target.mkdir(parents=True)
    manifest = {
        "format": "visionq-benchmark-v1",
        "frozen_at": datetime.now(timezone.utc).isoformat(),
        "notice": "Offline reviewer attestations only; not transport authorization",
        "route": route,
        "semantic_review": semantic_review,
        "files": {},
    }
    for split in ("development", "held-out"):
        data = (
            "\n".join(
                json.dumps(q.model_dump(), sort_keys=True, allow_nan=False)
                for q in records
                if q.split == split
            )
            + "\n"
        )
        path = target / f"{split}-questions-gold.jsonl"
        path.write_text(data)
        path.chmod(0o600)
        manifest["files"][path.name] = hashlib.sha256(data.encode()).hexdigest()
    (target / "manifest.json").write_text(json.dumps(manifest, indent=2))
