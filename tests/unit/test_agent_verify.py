from agent.contracts import Bundle, Draft
from agent.verify import finalize, verify


def test_failed_repair_preserves_supported_original_and_wrong_original():
    bundle = Bundle(
        snapshot_id="s",
        snapshot_sha256="a" * 64,
        evidence_kind="development-fixture",
        facts=[
            {
                "reference": "n0",
                "metric_name": "count",
                "value": 3,
                "unit": "images",
                "basis": {"scope": "a"},
            }
        ],
        passages=[],
        trace=[],
    )
    draft = Draft(
        status="answered",
        numeric_claims=[
            bundle.facts[0].model_dump(),
            {
                "reference": "n1",
                "metric_name": "count",
                "value": 999,
                "unit": "images",
                "basis": {},
            },
        ],
        document_claims=[],
        limitations=[],
    )
    before = draft.model_dump()
    checked = verify(draft, bundle)
    final = finalize(checked, repair_failed=True)
    assert final["status"] == "partial"
    assert final["numeric_claims"][0]["value"] == 3
    assert draft.model_dump() == before
    assert (
        finalize(
            {
                "numeric_claims": [],
                "document_claims": [],
                "rejected": checked["rejected"],
            },
            repair_failed=True,
        )["status"]
        == "abstained"
    )


def test_scope_and_document_support_are_not_guessed():
    bundle = Bundle(
        snapshot_id="s",
        snapshot_sha256="a" * 64,
        evidence_kind="development-fixture",
        facts=[],
        passages=[
            {
                "reference": "p",
                "text": "Confidence is not accuracy.",
                "citation": {"chunk_sha256": "a" * 64},
            }
        ],
        trace=[],
    )
    draft = Draft(
        status="answered",
        numeric_claims=[],
        document_claims=[{"reference": "p", "excerpt": "Confidence is accuracy."}],
        limitations=[],
    )
    assert verify(draft, bundle)["document_claims"] == []
