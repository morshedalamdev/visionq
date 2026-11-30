import pytest
from pydantic import ValidationError

from agent.contracts import Bundle, Draft, Plan


def test_plan_is_bounded_and_has_no_model_arguments():
    for body in [
        {"calls": [{"tool": "execute_sql"}]},
        {"calls": [{"tool": "get_batch_metrics", "arguments": {}}]},
        {"calls": [{"tool": "search_documents"}] * 4},
    ]:
        with pytest.raises(ValidationError):
            Plan.model_validate(body)


def test_draft_keeps_wrong_values_without_correction():
    draft = Draft(
        status="answered",
        numeric_claims=[
            {
                "reference": "n1",
                "metric_name": "count",
                "value": 999,
                "unit": "images",
                "basis": {},
            }
        ],
        document_claims=[],
        limitations=[],
    )
    assert draft.numeric_claims[0].value == 999
    with pytest.raises(ValidationError):
        Draft.model_validate({**draft.model_dump(), "answer": "unchecked prose"})


def test_projection_excludes_trace_and_snapshot():
    bundle = Bundle(
        snapshot_id="local-id",
        snapshot_sha256="a" * 64,
        evidence_kind="development-fixture",
        facts=[],
        passages=[],
        trace=[{"private": "not model context"}],
    )
    assert "private" not in str(bundle.projection())
    assert "snapshot_id" not in bundle.projection()


def test_application_projection_bounds_context_without_mutating_evidence():
    bundle = Bundle(
        snapshot_id="s",
        snapshot_sha256="a" * 64,
        evidence_kind="application-only",
        facts=[],
        passages=[
            {
                "reference": f"p{i}",
                "text": f"text {i}",
                "citation": {"chunk_id": f"p{i}"},
            }
            for i in range(4)
        ],
        trace=[],
    )
    before = bundle.model_dump()
    assert len(bundle.projection()["passages"]) == 1
    assert bundle.model_dump() == before
    bundle.evidence_kind = "development-fixture"
    assert len(bundle.projection()["passages"]) == 4
