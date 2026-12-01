"""Strict serializable contracts preserving original model claims."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, allow_inf_nan=False)


class ToolSelection(Strict):
    tool: Literal[
        "get_batch_metrics",
        "compare_batches",
        "get_quality_report",
        "get_run_provenance",
        "search_documents",
    ]


class Plan(Strict):
    calls: list[ToolSelection] = Field(max_length=3)


class NumericClaim(Strict):
    reference: str = Field(min_length=1, max_length=128)
    metric_name: str = Field(min_length=1, max_length=128)
    value: int | float
    unit: str = Field(min_length=1, max_length=64)
    # All scope, denominator, filter and comparison fields must match evidence.
    basis: dict


class DocumentClaim(Strict):
    reference: str = Field(min_length=1, max_length=128)
    excerpt: str = Field(min_length=1, max_length=2000)


class Draft(Strict):
    status: Literal["answered", "partial", "clarification", "abstained"]
    numeric_claims: list[NumericClaim] = Field(max_length=12)
    document_claims: list[DocumentClaim] = Field(max_length=4)
    # Fixed reasons cannot smuggle unsupported narrative into rendered answers.
    limitations: list[
        Literal[
            "missing_evidence",
            "unsupported_claims",
            "incomplete_coverage",
            "document_entailment_not_proven",
        ]
    ] = Field(max_length=4)


class Fact(Strict):
    reference: str
    metric_name: str
    value: int | float
    unit: str
    basis: dict


class Passage(Strict):
    reference: str
    text: str = Field(max_length=4000)
    citation: dict


class Bundle(Strict):
    snapshot_id: str
    snapshot_sha256: str
    evidence_kind: Literal[
        "development-fixture",
        "application-only",
        "restricted-local",
        "azure-research",
        "study-release",
    ]
    facts: list[Fact] = Field(max_length=24)
    passages: list[Passage] = Field(max_length=4)
    trace: list[dict] = Field(max_length=3)

    @model_validator(mode="after")
    def unique_references(self):
        refs = [x.reference for x in [*self.facts, *self.passages]]
        if len(refs) != len(set(refs)):
            raise ValueError("duplicate evidence reference")
        return self

    def projection(self) -> dict:
        # Never include the complete snapshot, detailed findings or raw trace.
        selected = (
            self.passages[:1]
            if self.evidence_kind == "application-only"
            else self.passages
        )
        return {
            "evidence_kind": self.evidence_kind,
            "facts": [x.model_dump() for x in self.facts],
            "passages": [{"reference": x.reference, "text": x.text} for x in selected],
        }
