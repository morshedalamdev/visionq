import asyncio
import json

from mcp_support import (
    analytics_scope,
    build_corpus,
    build_inference_scope,
    prediction,
    run_scope,
)
from test_mcp_server import serve

from agent.contracts import Draft, Plan
from agent.tools import MCPClient
from analytics.service import capture_context_snapshot
from benchmark.experiment import Results, run_development, score_review
from mcp_server.config import MCPSettings
from mcp_server.server import create_mcp_app
from model_client.generation import GenerationResult
from retrieval.embeddings import DeterministicEmbeddingBackend
from retrieval.service import build_index


def test_shared_evidence_and_same_draft(postgres_engine, tmp_path):
    fixture = build_inference_scope(postgres_engine, tmp_path, "paired-experiment")
    run = run_scope(fixture, "cpu", prediction)
    scope = analytics_scope(fixture, run)
    raw = capture_context_snapshot(
        postgres_engine, [("primary", scope)], ["batch_image_count"]
    )
    value = raw["payload"]["scope_set"][0]["evidence"]["metrics"][0]["value"]
    manifest = build_corpus(tmp_path)
    manifest.write_text(
        json.dumps(
            {
                **json.loads(manifest.read_text()),
                "corpus_name": "paired-experiment-fixture",
            }
        )
    )
    (manifest.parent / "metrics.md").write_text(
        f"# Metrics\nSelected batch membership: {value} images."
    )
    backend = DeterministicEmbeddingBackend()
    index = build_index(postgres_engine, manifest, backend)
    snapshot = capture_context_snapshot(
        postgres_engine,
        [("primary", scope)],
        ["batch_image_count"],
        index["corpus_id"],
        index["index"]["id"],
    )
    calls = []

    class Generator:
        async def generate(self, schema, **args):
            calls.append(args["operation"])
            if schema is Plan:
                parsed = Plan(
                    calls=[{"tool": "get_batch_metrics"}, {"tool": "search_documents"}]
                )
            else:
                evidence = args["context"]["evidence"]
                passage = next(
                    p for p in evidence["passages"] if "membership" in p["text"]
                )
                facts = evidence["facts"][:1]
                if facts and args["operation"] == "answer":
                    facts = [{**facts[0], "value": value + 100}]
                parsed = Draft(
                    status="answered",
                    numeric_claims=facts,
                    document_claims=[
                        {"reference": passage["reference"], "excerpt": passage["text"]}
                    ],
                    limitations=[],
                )
            return GenerationResult(
                "fixture", "1", parsed.model_dump_json(), parsed, "stop"
            )

    path = tmp_path / "trial.sqlite"

    async def execute():
        token = "fixture-experiment-operator-token"
        async with serve(
            create_mcp_app(postgres_engine, backend, MCPSettings(token=token))
        ) as url:
            return await run_development(
                snapshot,
                "fixture-count",
                "How many images belong to the selected batch?",
                Generator(),
                MCPClient(url, token),
                Results(path),
                model="fixture",
                revision="1",
            )

    trial = asyncio.run(execute())
    store = Results(path)
    assert calls.count("answer") == 2 and calls.count("repair") == 1
    b1 = store.read(trial, "B1.evidence")[0]
    assert not b1["facts"] and [t["tool"] for t in b1["trace"]] == ["search_documents"]
    draft, digest = store.read(trial, "B2.draft")
    assert json.loads(draft["raw"])["numeric_claims"][0]["value"] == value + 100
    filtered = store.read(trial, "P.filter")[0]
    final = store.read(trial, "P.final")[0]
    assert filtered["draft_sha256"] == final["draft_sha256"] == digest
    assert filtered["evidence_sha256"] == final["evidence_sha256"] == draft["evidence"]
    assert filtered["answer"]["status"] == "partial"
    assert final["answer"]["numeric_claims"][0]["value"] == value
    grade = score_review(
        expected_action="answer",
        observed_action="answer",
        fact_matches=[True],
        unsupported=0,
        claim_count=2,
    )
    store.append(trial, "grade.P.final", grade)
    assert store.read(trial, "grade.P.final")[0]["complete"] == 1
    from benchmark.report import CONDITIONS, grade_trial, report

    reviews = {}
    for arm in CONDITIONS:
        reviews[arm] = score_review(
            expected_action="answer",
            observed_action="partial" if arm == "P.filter" else "answer",
            fact_matches=[arm in ("B1", "P.final")],
            unsupported=int(arm == "B2"),
            claim_count=2,
        )
    grade_trial(store, trial, reviews)
    summary = report(path)
    assert summary["classification"] == "synthetic development fixture"
    assert summary["paired"]["P.final minus B2"]["difference"] == 1
    assert summary["conditions"]["B2"]["unsupported_rate"] == 0.5
