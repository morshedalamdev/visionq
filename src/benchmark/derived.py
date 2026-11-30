"""Local-only candidate aggregate exports. This module has no transport capability."""

from __future__ import annotations

import hashlib
import json
from collections import Counter
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class AggregateScope(BaseModel):
    """Closed candidate payload: no arbitrary metadata, paths, IDs or row data."""

    model_config = ConfigDict(extra="forbid", strict=True, allow_inf_nan=False)
    scope: str = Field(pattern=r"^S[0-9]{2}$")
    kind: Literal["whole-run", "analytical-cohort"]
    model: Literal["M01"] = "M01"
    dataset: Literal["D01"] = "D01"
    processed_image_count: int = Field(ge=0)
    predicted_box_count: int = Field(ge=0)
    images_with_prediction: int = Field(ge=0)
    zero_detection_count: int = Field(ge=0)
    failed_image_count: int = Field(ge=0)
    pending_image_count: int = Field(ge=0)
    running_image_count: int = Field(ge=0)
    confidence_threshold: float = Field(ge=0, le=1)

    @model_validator(mode="after")
    def coherent(self):
        if (
            self.images_with_prediction + self.zero_detection_count
            != self.processed_image_count
        ):
            raise ValueError("successful image partition mismatch")
        if self.predicted_box_count < self.images_with_prediction:
            raise ValueError("boxes cannot be fewer than positive images")
        return self


def cohorts(export: dict, threshold: float) -> tuple[list[AggregateScope], dict]:
    """Partition complete successful saved results by input hash, never outcome.

    Produces candidates, not registered executable analytics snapshots. Original
    run IDs and membership stay in the returned LOCAL-ONLY audit map.
    """
    runs = export["inference_runs"]
    if len(runs) != 1 or runs[0]["status"] != "succeeded":
        raise ValueError("requires one completed run")
    run = runs[0]
    rows = export["image_results"]
    if len(rows) != run["expected_items"] or len({r["asset_id"] for r in rows}) != len(
        rows
    ):
        raise ValueError("incomplete or duplicate result membership")
    if any(r["run_id"] != run["id"] or r["status"] != "succeeded" for r in rows):
        raise ValueError("requires complete successful source rows")
    # Hash partition fixed before any model experiments; not chosen for contrasts.
    sides = [[], []]
    for row in rows:
        side = int(hashlib.sha256(row["image_sha256"].encode()).hexdigest(), 16) % 2
        sides[side].append(row)
    counts = Counter()
    seen = set()
    members = {r["asset_id"] for r in rows}
    for box in export["detections"]:
        key = (box["asset_id"], box["ordinal"])
        if box["run_id"] != run["id"] or box["asset_id"] not in members or key in seen:
            raise ValueError("invalid detection scope or duplicate")
        seen.add(key)
        counts[box["asset_id"]] += 1
    if any(counts[r["asset_id"]] != r["detection_count"] for r in rows):
        raise ValueError("raw row totals disagree")
    scopes, local = [], {}
    for i, selected in enumerate([rows, *sides], 1):
        if not selected:
            raise ValueError(
                "empty cohort; do not choose a new split to force a contrast"
            )
        name = f"S{i:02}"
        positives = sum(counts[r["asset_id"]] > 0 for r in selected)
        scopes.append(
            AggregateScope(
                scope=name,
                kind="whole-run" if i == 1 else "analytical-cohort",
                processed_image_count=len(selected),
                predicted_box_count=sum(counts[r["asset_id"]] for r in selected),
                images_with_prediction=positives,
                zero_detection_count=len(selected) - positives,
                failed_image_count=0,
                pending_image_count=0,
                running_image_count=0,
                confidence_threshold=threshold,
            )
        )
        local[name] = {
            "source_run_id": run["id"],
            "asset_ids": sorted(r["asset_id"] for r in selected),
        }
    return scopes, local


def textual_export(scope: AggregateScope) -> str:
    """Deterministic source-fact export; no question or gold schema accepted."""
    rows = scope.model_dump()
    return "\n".join(f"{key}: {value}" for key, value in rows.items()) + "\n"


def candidate_package(scopes: list[AggregateScope]) -> dict:
    if len({s.scope for s in scopes}) != len(scopes):
        raise ValueError("duplicate scope alias")
    payload = {
        "format": "visionq-derived-candidate-v1",
        "scopes": [s.model_dump() for s in scopes],
    }
    return {
        "status": "rights-unresolved-owner-approval-required",
        "transfer_authorized": False,
        "payload": payload,
        "payload_sha256": hashlib.sha256(
            json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()
        ).hexdigest(),
        "exports": {s.scope: textual_export(s) for s in scopes},
    }


class SupportingFields(BaseModel):
    """Exact additional candidate fields; this is not an activated transport schema."""

    model_config = ConfigDict(extra="forbid", strict=True, allow_inf_nan=False)
    scope: Literal["S01"]
    class_alias: Literal["C01"]
    class_predicted_box_count: int = Field(ge=0)
    class_images_with_prediction: int = Field(ge=0)
    class_denominator: int = Field(gt=0)
    batch_member_count: int = Field(gt=0)
    dataset: Literal["D01"]
    model: Literal["M01"]
    selection: Literal["SEL01"]
    image_size: int = Field(gt=0)
    nms_iou: float = Field(ge=0, le=1)
    ruleset: Literal["m2t2-v1"]
    quality_scope: Literal["D01-whole-catalog"]
    error_findings: int = Field(ge=0)
    warning_findings: int = Field(ge=0)
    non_null_error_asset_count: int = Field(ge=0)

    @model_validator(mode="after")
    def coherent(self):
        if self.class_images_with_prediction > self.class_denominator:
            raise ValueError("class numerator exceeds denominator")
        if self.class_predicted_box_count < self.class_images_with_prediction:
            raise ValueError("class boxes fewer than positive images")
        return self
