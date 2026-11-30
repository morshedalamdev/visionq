"""Candidate-only exports must exclude arbitrary restricted material."""

import pytest
from pydantic import ValidationError

from benchmark.derived import AggregateScope, candidate_package, cohorts


def scope():
    return AggregateScope(
        scope="S01",
        kind="whole-run",
        processed_image_count=2,
        predicted_box_count=3,
        images_with_prediction=1,
        zero_detection_count=1,
        failed_image_count=0,
        pending_image_count=0,
        running_image_count=0,
        confidence_threshold=0.31,
    )


@pytest.mark.parametrize(
    "field",
    [
        "asset_id",
        "boxes",
        "annotations",
        "source_path",
        "checkpoint_sha256",
        "gold",
        "question",
        "metadata",
    ],
)
def test_restricted_fields_rejected(field):
    payload = scope().model_dump()
    payload[field] = "forbidden"
    with pytest.raises(ValidationError):
        AggregateScope.model_validate(payload)


@pytest.mark.parametrize(
    "value", ["real-run-uuid", "/private/source", "S01\nsecret", "S001"]
)
def test_alias_cannot_carry_metadata(value):
    payload = scope().model_dump()
    payload["scope"] = value
    with pytest.raises(ValidationError):
        AggregateScope.model_validate(payload)


def test_candidate_is_never_authorization():
    package = candidate_package([scope()])
    assert package["transfer_authorized"] is False
    assert package["status"] == "rights-unresolved-owner-approval-required"
    assert "asset_id" not in str(package)


def test_invalid_totals():
    payload = scope().model_dump()
    payload["processed_image_count"] = 5
    with pytest.raises(ValueError, match="partition"):
        AggregateScope.model_validate(payload)


def test_cohort_invalid_rows_rejected():
    with pytest.raises(ValueError, match="one completed"):
        cohorts({"inference_runs": []}, 0.31)


def test_duplicate_alias_rejected():
    with pytest.raises(ValueError, match="duplicate"):
        candidate_package([scope(), scope()])


def test_supporting_fields_reject_metadata():
    from benchmark.derived import SupportingFields

    with pytest.raises(ValidationError):
        SupportingFields.model_validate(
            {"scope": "S01", "metadata": {"source": "private"}}
        )


def test_analytics_rejects_invalid_cohort_selector():
    from analytics.metrics import AnalyticsScope, MetricDefinitionError

    for selector in (-1, 2, True, "1"):
        with pytest.raises(MetricDefinitionError, match="cohort_side"):
            AnalyticsScope("dataset", "batch", "run", cohort_side=selector)
