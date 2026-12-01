"""Offline paired development reporting from persisted experiment stages."""

import argparse
import json
import random
import sqlite3
from collections import defaultdict
from pathlib import Path
from statistics import mean

from benchmark.experiment import Results

CONDITIONS = ("B1", "B2", "P.filter", "P.final")
STAGES = ("B1.draft", "B2.draft", "P.filter", "P.final")


def grade_trial(store, run, reviews):
    """Record one complete reviewed question. Errors remain in all denominators."""
    if set(reviews) != set(CONDITIONS):
        raise ValueError("one review per condition required")
    scores = {}
    for condition, stage in zip(CONDITIONS, STAGES, strict=True):
        try:
            _, digest = store.read(run, stage)
        except TypeError:
            _, digest = store.read(
                run, ("B1" if condition == "B1" else "B2") + ".failure"
            )
            if reviews[condition]["complete"]:
                raise ValueError(
                    "failed trials cannot receive success credit"
                ) from None
        grade = reviews[condition]
        if grade["complete"] not in (0, 1) or grade["questions"] != 1:
            raise ValueError("invalid question grade")
        scores[condition] = {"stage_sha256": digest, "grade": grade}
    store.append(run, "paired.grades", scores)


def report(path, *, held_out=False):
    store = Results(path)
    with sqlite3.connect(path) as db:
        runs = [
            r
            for (r,) in db.execute(
                "SELECT run FROM stages WHERE stage='protocol' ORDER BY run"
            )
        ]
    if not runs:
        raise ValueError("no trials")
    by_question = defaultdict(list)
    for run in runs:
        protocol, _ = store.read(run, "protocol")
        grades, _ = store.read(run, "paired.grades")
        by_question[protocol["question_id"]].append(grades)
    if held_out:
        scheduled = {f"T{i:02}" for i in range(1, 49)}
        if set(by_question) != scheduled or any(
            len(rows) != 1 for rows in by_question.values()
        ):
            raise ValueError(
                "held-out report requires exactly one graded trial per scheduled question"
            )
        ordered = {qid: by_question[qid] for qid in sorted(scheduled)}
        sensitivity = {
            qid: rows for qid, rows in ordered.items() if qid not in {"T03", "T46"}
        }
        return {
            "primary": _summarize(ordered, "held-out primary"),
            "sensitivity": _summarize(sensitivity, "held-out sensitivity"),
            "sensitivity_exclusions": ["T03", "T46"],
        }
    return _summarize(by_question, "synthetic development fixture")


def _summarize(by_question, classification):
    rates = {}
    for arm in CONDITIONS:
        records = [g[arm]["grade"] for repeats in by_question.values() for g in repeats]
        facts = sum(g["required_facts"] for g in records)
        claims = sum(g["claims"] for g in records)
        rates[arm] = {
            "complete_rate": mean(
                mean(g[arm]["grade"]["complete"] for g in repeats)
                for repeats in by_question.values()
            ),
            "correct_facts": sum(g["correct_facts"] for g in records),
            "required_facts": facts,
            "fact_recall": sum(g["correct_facts"] for g in records) / facts
            if facts
            else None,
            "unsupported_rate": sum(g["unsupported_claims"] for g in records) / claims
            if claims
            else None,
        }
    comparisons = {}
    for left, right in (
        ("B1", "B2"),
        ("B2", "P.filter"),
        ("P.filter", "P.final"),
        ("B2", "P.final"),
    ):
        differences = [
            mean(
                g[right]["grade"]["complete"] - g[left]["grade"]["complete"]
                for g in repeats
            )
            for repeats in by_question.values()
        ]
        rng = random.Random(42)
        samples = sorted(
            mean(rng.choices(differences, k=len(differences))) for _ in range(1000)
        )
        comparisons[f"{right} minus {left}"] = {
            "difference": mean(differences),
            "question_bootstrap_95": [samples[24], samples[974]],
        }
    return {
        "classification": classification,
        "questions": len(by_question),
        "trials": sum(map(len, by_question.values())),
        "conditions": rates,
        "paired": comparisons,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("database", type=Path)
    parser.add_argument("--held-out", action="store_true")
    args = parser.parse_args()
    print(json.dumps(report(args.database, held_out=args.held_out), indent=2))


def grade_answer(
    *,
    question,
    answer,
    fact_matches,
    unsupported_claims,
    citation_support,
    failed=False,
):
    """Convert blinded human judgments to counts with explicit denominators."""
    status = {
        "answered": "answer",
        "partial": "partial",
        "clarification": "clarify",
        "abstained": "abstain",
    }
    claims = answer.get("numeric_claims", []) + answer.get("document_claims", [])
    if (
        len(fact_matches) != len(question.facts)
        or len(unsupported_claims) != len(claims)
        or len(citation_support) != len(claims)
    ):
        raise ValueError(
            "grade requires a judgment for each required fact and emitted claim"
        )
    from benchmark.experiment import score_review

    result = score_review(
        expected_action=question.expected_action,
        observed_action=status.get(answer.get("status")),
        fact_matches=fact_matches,
        unsupported=sum(unsupported_claims),
        claim_count=len(claims),
        failed=failed,
    )
    result.update(
        action_correct=int(
            not failed and status.get(answer.get("status")) == question.expected_action
        ),
        answerable=int(question.expected_action in {"answer", "partial"}),
        substantive_attempt=int(not failed and bool(claims)),
        claims_with_support=sum(citation_support),
    )
    return result
