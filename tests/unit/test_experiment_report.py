from types import SimpleNamespace

import pytest

from benchmark.report import grade_answer


def test_failed_abstention_stays_in_denominator():
    question = SimpleNamespace(expected_action="abstain", facts=[])
    grade = grade_answer(
        question=question,
        answer={"status": "abstained"},
        fact_matches=[],
        unsupported_claims=[],
        citation_support=[],
        failed=True,
    )
    assert (grade["complete"], grade["questions"], grade["unsupported_rate"]) == (
        0,
        1,
        None,
    )


def test_incomplete_fact_review_fails():
    with pytest.raises(ValueError, match="judgment"):
        grade_answer(
            question=SimpleNamespace(facts=[1]),
            answer={},
            fact_matches=[],
            unsupported_claims=[],
            citation_support=[],
        )
