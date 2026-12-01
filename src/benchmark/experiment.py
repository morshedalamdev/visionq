"""Paired experimental conditions. Gold and grader annotations never enter generation."""

import asyncio
import hashlib
import json
import sqlite3
import time
from pathlib import Path
from uuid import uuid4

from agent.contracts import Bundle, Draft, Plan
from agent.service import ANSWER_PROMPT, PLAN_PROMPT, REPAIR_PROMPT
from agent.tools import collect
from agent.verify import finalize, verify


def encode(value):
    return json.dumps(
        value,
        ensure_ascii=False,
        sort_keys=True,
        allow_nan=False,
        separators=(",", ":"),
    )


class Results:
    def __init__(self, path: Path):
        self.path = path
        with sqlite3.connect(path) as db:
            db.execute(
                "CREATE TABLE IF NOT EXISTS stages (run TEXT, stage TEXT, body TEXT NOT NULL, digest TEXT NOT NULL, PRIMARY KEY(run,stage))"
            )

    def append(self, run, stage, value):
        body = encode(value)
        digest = hashlib.sha256(body.encode()).hexdigest()
        with sqlite3.connect(self.path) as db:
            db.execute(
                "INSERT INTO stages VALUES (?,?,?,?)", (run, stage, body, digest)
            )
        return digest

    def read(self, run, stage):
        with sqlite3.connect(self.path) as db:
            body, digest = db.execute(
                "SELECT body,digest FROM stages WHERE run=? AND stage=?", (run, stage)
            ).fetchone()
        if hashlib.sha256(body.encode()).hexdigest() != digest:
            raise ValueError("result digest mismatch")
        return json.loads(body), digest


async def run_development(
    snapshot, question_id, question, generator, tools, results, *, model, revision
):
    """Run a paired fixture trial with the same adapter, corpus, snapshot and answer schema."""
    scopes = snapshot["payload"]["scope_set"]
    if not scopes or any(
        s["evidence"]["provenance"]["dataset"]["evidence_kind"] != "synthetic"
        for s in scopes
    ):
        raise ValueError("development execution requires synthetic dataset scopes")
    return await _run_pair(
        snapshot,
        question_id,
        question,
        generator,
        tools,
        results,
        model=model,
        revision=revision,
        evidence_kind="development-fixture",
    )


async def run_held_out(
    snapshot,
    question_id,
    question,
    generator,
    tools,
    results,
    *,
    manifest_path,
    manifest_sha256,
    execution_profile_sha256,
):
    """Validate the offline freeze before calling either arm of a scheduled trial."""
    from analytics.metrics import content_sha256

    raw = Path(manifest_path).read_bytes()
    if hashlib.sha256(raw).hexdigest() != manifest_sha256:
        raise ValueError("experiment manifest checksum mismatch")
    manifest = json.loads(raw)
    expected = {f"T{i:02}" for i in range(1, 49)}
    if (
        manifest["format"] != "visionq-private-study-freeze-v1"
        or manifest["execution_profile_sha256"] != execution_profile_sha256
        or not manifest["development_verified"]
        or set(manifest["questions"]) != expected
        or question_id not in expected
        or (generator.model, generator.revision)
        != (manifest["model"], manifest["revision"])
    ):
        raise ValueError("run is outside the frozen experiment profile or schedule")
    item = manifest["questions"][question_id]
    pin = snapshot["payload"]["pinned_retrieval"]
    if (
        item["text_sha256"] != hashlib.sha256(question.encode()).hexdigest()
        or str(snapshot["id"]) != item["snapshot_id"]
        or content_sha256(snapshot["payload"]) != item["snapshot_sha256"]
        or snapshot["payload_sha256"] != item["snapshot_sha256"]
        or pin["retrieval_index_id"] != manifest["retrieval_index_id"]
        or pin["corpus_version_id"] != manifest["corpus_version_id"]
        or not snapshot["payload"]["scope_set"]
        or any(
            s["evidence"]["provenance"]["dataset"]["evidence_kind"] != "released"
            for s in snapshot["payload"]["scope_set"]
        )
    ):
        raise ValueError("held-out question or evidence differs from freeze")
    return await _run_pair(
        snapshot,
        question_id,
        question,
        generator,
        tools,
        results,
        model=generator.model,
        revision=generator.revision,
        evidence_kind="study-release",
        freeze_sha256=manifest_sha256,
    )


async def _run_pair(
    snapshot,
    question_id,
    question,
    generator,
    tools,
    results,
    *,
    model,
    revision,
    evidence_kind,
    freeze_sha256=None,
):
    pin = snapshot["payload"]["pinned_retrieval"]
    if not pin:
        raise ValueError("shared retrieval index required")
    run = str(uuid4())
    base = {"question_id": question_id, "question": question}
    results.append(
        run,
        "protocol",
        {
            **base,
            **({"freeze_sha256": freeze_sha256} if freeze_sha256 else {}),
            "model": model,
            "revision": revision,
            "snapshot": snapshot["id"],
            "hash": snapshot["payload_sha256"],
            "retrieval": pin,
            "top_k": 4,
            "temperature": 0,
            "deadline_seconds": 120,
            "plan_tokens": 500,
            "answer_tokens": 240,
            "answer_schema": Draft.model_json_schema(),
            "prompts": [PLAN_PROMPT, ANSWER_PROMPT, REPAIR_PROMPT],
        },
    )

    async def generate(schema, operation, system, context, tokens):
        output = await generator.generate(
            schema,
            operation=operation,
            system=system,
            context=context,
            max_tokens=tokens,
            timeout_seconds=max(0.001, deadline - time.monotonic()),
        )
        if (output.model, output.revision) != (model, revision):
            raise ValueError("model identity mismatch")
        return output

    order = ["B1", "B2"]
    if hashlib.sha256(question_id.encode()).digest()[0] % 2:
        order.reverse()
    for arm in order:
        start = time.monotonic()
        deadline = start + 120
        try:
            async with asyncio.timeout_at(asyncio.get_running_loop().time() + 120):
                if arm == "B1":
                    plan = Plan(calls=[{"tool": "search_documents"}])
                else:
                    generated = await generate(Plan, "plan", PLAN_PROMPT, base, 500)
                    plan = generated.parsed
                    results.append(
                        run,
                        "B2.plan",
                        {"raw": generated.raw_content, "plan": plan.model_dump()},
                    )
                bundle = await collect(snapshot, plan, question, tools, evidence_kind)
                evidence_hash = results.append(
                    run, arm + ".evidence", bundle.model_dump()
                )
                context = {**base, "evidence": bundle.projection()}
                answer = await generate(Draft, "answer", ANSWER_PROMPT, context, 240)
                results.append(
                    run,
                    arm + ".draft",
                    {
                        "raw": answer.raw_content,
                        "draft": answer.parsed.model_dump(),
                        "evidence": evidence_hash,
                        "seconds": time.monotonic() - start,
                    },
                )
                if arm == "B1":
                    continue
                saved, draft_hash = results.read(run, "B2.draft")
                data, digest = results.read(run, "B2.evidence")
                if saved["evidence"] != digest:
                    raise ValueError("draft evidence mismatch")
                bundle = Bundle.model_validate(data)
                original = Draft.model_validate(saved["draft"])
                checks = verify(original, bundle)
                lineage = {"draft_sha256": draft_hash, "evidence_sha256": digest}

                def filtered(repaired=None, failed=False):
                    final = finalize(checks, repaired, repair_failed=failed)
                    if not checks["rejected"] and original.status in {
                        "partial",
                        "clarification",
                        "abstained",
                    }:
                        final["status"] = original.status
                    return final

                results.append(
                    run, "P.filter", {**lineage, "checks": checks, "answer": filtered()}
                )
                repaired = None
                failed = False
                if checks["rejected"]:
                    try:
                        repair = await generate(
                            Draft,
                            "repair",
                            REPAIR_PROMPT,
                            {
                                **base,
                                "evidence": bundle.projection(),
                                "repair_requested": True,
                            },
                            240,
                        )
                        results.append(
                            run,
                            "P.repair",
                            {
                                "raw": repair.raw_content,
                                "draft": repair.parsed.model_dump(),
                            },
                        )
                        repaired = verify(repair.parsed, bundle)
                    except (
                        TimeoutError,
                        ValueError,
                        RuntimeError,
                        asyncio.CancelledError,
                    ) as exc:
                        if (
                            isinstance(exc, asyncio.CancelledError)
                            and time.monotonic() < deadline
                        ):
                            raise
                        failed = True
                        results.append(
                            run,
                            "P.repair_failure",
                            {
                                "type": type(exc).__name__,
                                "raw": getattr(exc, "raw_content", None),
                            },
                        )
                results.append(
                    run,
                    "P.final",
                    {
                        **lineage,
                        "answer": filtered(repaired, failed),
                        "seconds": time.monotonic() - start,
                    },
                )
        except (TimeoutError, ValueError, RuntimeError) as exc:
            results.append(
                run,
                arm + ".failure",
                {
                    "type": type(exc).__name__,
                    "raw": getattr(exc, "raw_content", None),
                    "seconds": time.monotonic() - start,
                },
            )
    return run


def score_review(
    *,
    expected_action,
    observed_action,
    fact_matches,
    unsupported,
    claim_count,
    failed=False,
):
    """Aggregate an offline grader's atomic judgments. Errors stay in the denominator."""
    if not 0 <= unsupported <= claim_count:
        raise ValueError("invalid claim counts")
    return {
        "questions": 1,
        "complete": int(
            not failed
            and observed_action == expected_action
            and all(fact_matches)
            and unsupported == 0
        ),
        "required_facts": len(fact_matches),
        "correct_facts": 0 if failed else sum(fact_matches),
        "unsupported_claims": unsupported,
        "claims": claim_count,
        "unsupported_rate": unsupported / claim_count if claim_count else None,
    }
