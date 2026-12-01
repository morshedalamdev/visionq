import pytest

from benchmark.experiment import Results
from benchmark.report import CONDITIONS, report


def test_frozen_primary_and_sensitivity_require_all_items(tmp_path):
    db = tmp_path / "grading.sqlite"
    store = Results(db)
    for n in range(1, 49):
        if n == 48:
            with pytest.raises(ValueError, match="exactly one"):
                report(db, held_out=True)
        qid = f"T{n:02}"
        store.append(qid, "protocol", {"question_id": qid})
        achieved = int(qid not in {"T03", "T46"})
        grade = {
            "complete": achieved,
            "correct_facts": achieved,
            "required_facts": 1,
            "claims": achieved,
            "unsupported_claims": 0,
        }
        store.append(
            qid, "paired.grades", {key: {"grade": grade} for key in CONDITIONS}
        )
    result = report(db, held_out=True)
    assert result["primary"]["questions"] == 48
    assert result["primary"]["conditions"]["B1"]["complete_rate"] == 46 / 48
    assert result["sensitivity"]["questions"] == 46
    assert result["sensitivity"]["conditions"]["B1"]["complete_rate"] == 1
    store.append("duplicate", "protocol", {"question_id": "T01"})
    store.append("duplicate", "paired.grades", {})
    with pytest.raises(ValueError, match="exactly one"):
        report(db, held_out=True)
