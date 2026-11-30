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


def report(path):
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
        "classification": "synthetic development fixture",
        "questions": len(by_question),
        "trials": len(runs),
        "conditions": rates,
        "paired": comparisons,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("database", type=Path)
    print(json.dumps(report(parser.parse_args().database), indent=2))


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
