"""Build exact grants for the approved operational question from live MCP evidence.

Run inside the detector API environment with the target release code on PYTHONPATH.
Writes a policy and question registry to an operator-supplied staging directory.
"""

import argparse
import asyncio
import hashlib
import json
import os
from pathlib import Path

from agent.contracts import Draft, Plan
from agent.service import ANSWER_PROMPT, DEPLOYED_PLAN_PROMPT, REPAIR_PROMPT
from agent.tools import MCPClient, collect
from analytics.metrics import AnalyticsScope
from analytics.service import capture_context_snapshot, read_snapshot
from model_client.authorization import ModelPolicy, request_bytes, request_sha256
from model_client.generation import generation_from_environment
from retrieval.embeddings import live_backend_from_environment
from retrieval.service import build_index, load_manifest, search
from worker.db import database

PERFORMANCE_SHA = "c9625f52019aa1ebac03ee77f33e901f5b887e9b133a5679b5ab6778254dea4a"
DOCUMENT_QUESTION = "According to the detector performance documentation, which device was used to measure latency?"
SCOPE = AnalyticsScope.from_values(
    "dc3b8671-354c-5393-930a-0e98cb0c04fd",
    "11ca8c10-8639-5ec6-9bf0-f99c42fefd53",
    "fe274f2d-4def-575b-8aa1-a46c04f61624",
)
QUESTION = "How many predicted boxes were recorded for the released NEU-DET test batch?"
QUESTION_ID = "neu-test-box-count"


async def prepare(output):
    registry = json.loads(Path(os.environ["VISIONQ_AGENT_CONFIG"]).read_bytes())
    engine = database()
    manual = read_snapshot(engine, registry["questions"]["dev-metrics"]["snapshot_id"])
    pin = manual["payload"]["pinned_retrieval"]
    snapshot = capture_context_snapshot(
        engine,
        [("primary", SCOPE)],
        ["predicted_box_count"],
        pin["corpus_version_id"],
        pin["retrieval_index_id"],
    )
    evidence = snapshot["payload"]["scope_set"][0]["evidence"]
    if {row["kind"] for row in evidence["evaluation_links"]["items"]} != {
        "evaluation",
        "performance",
    }:
        raise ValueError("missing evaluation or performance lineage")
    mcp = MCPClient(os.environ["VISIONQ_MCP_URL"], os.environ["VISIONQ_MCP_TOKEN"])
    bundle = await collect(
        snapshot,
        Plan.model_validate({"calls": [{"tool": "get_batch_metrics"}]}),
        QUESTION,
        mcp,
        "azure-research",
    )
    if (
        len(bundle.facts) != 1
        or bundle.facts[0].value != 553
        or bundle.facts[0].metric_name != "predicted_box_count"
    ):
        raise ValueError("live MCP output differs from the sealed release")
    output.mkdir(mode=0o700, exist_ok=True)
    policy_path = output / "research-policy.json"
    performance = next(
        row
        for row in evidence["evaluation_links"]["items"]
        if row["kind"] == "performance"
    )
    if (
        performance["sha256"] != PERFORMANCE_SHA
        or performance["results"]["settings"]["device"] != "mps"
    ):
        raise ValueError("unexpected performance source or device")
    source = "Detector latency was measured on the Apple MPS device with a batch size of one."
    corpus = output / "performance-corpus"
    corpus.mkdir(exist_ok=True)
    (corpus / "measurement.md").write_text(source)
    manifest = corpus / "manifest.json"
    manifest.write_text(
        json.dumps(
            {
                "corpus_name": "visionq-neu-det-measurement",
                "version": 1,
                "evidence_kind": "approved",
                "documents": [
                    {
                        "key": "measurement",
                        "version": "1",
                        "title": "NEU-DET detector performance",
                        "source": "measurement.md",
                        "classification": "approved",
                        "metadata": {"performance_manifest_sha256": PERFORMANCE_SHA},
                        "content_sha256": hashlib.sha256(source.encode()).hexdigest(),
                    }
                ],
            }
        )
    )
    prepared = load_manifest(manifest)
    embedding = live_backend_from_environment()
    endpoint = os.environ["VLLM_EMBEDDING_BASE_URL"].rstrip("/") + "/embeddings"
    grants = []
    for operation, inputs in [
        (
            "embed_documents",
            [embedding.profile.document_prefix + c["text"] for c in prepared.chunks],
        ),
        ("embed_queries", [embedding.profile.query_prefix + DOCUMENT_QUESTION]),
    ]:
        body = request_bytes({"model": embedding.profile.model, "input": inputs})
        grants.append(
            dict(
                endpoint=endpoint,
                model=embedding.profile.model,
                operation=operation,
                body_sha256=request_sha256(body),
                review_reference=PERFORMANCE_SHA,
            )
        )

    def write_policy():
        policy = ModelPolicy(
            format="visionq-model-policy-v1",
            scope="private-azure-research",
            grants=grants,
        )
        policy_path.write_text(policy.model_dump_json())

    write_policy()
    os.environ["VISIONQ_MODEL_POLICY_PATH"] = str(policy_path.resolve())
    index = build_index(engine, manifest, embedding)
    corpus_id, index_id = index["corpus_id"], index["index"]["id"]
    doc_snapshot = capture_context_snapshot(
        engine, [("primary", SCOPE)], ["predicted_box_count"], corpus_id, index_id
    )
    hits = search(engine, embedding, corpus_id, index_id, DOCUMENT_QUESTION, 4)[
        "results"
    ]
    if len(hits) != 1 or hits[0]["text"] != source:
        raise ValueError("real retrieval did not return the sealed performance excerpt")
    doc_projection = {
        "evidence_kind": "azure-research",
        "facts": [],
        "passages": [{"reference": hits[0]["chunk_id"], "text": source}],
    }
    generator = generation_from_environment()

    class Captured(Exception):
        pass

    def capture(endpoint, operation, body):
        grants.append(
            dict(
                endpoint=endpoint,
                model=generator.model,
                operation=operation,
                body_sha256=request_sha256(body),
                review_reference=f"M6 operational snapshot {bound['id']}",
            )
        )
        raise Captured

    generator.authorize = capture
    for qid, question, projection, bound in [
        (QUESTION_ID, QUESTION, bundle.projection(), snapshot),
        ("neu-performance-device", DOCUMENT_QUESTION, doc_projection, doc_snapshot),
    ]:
        registry["questions"][qid] = {
            "question": question,
            "snapshot_id": str(bound["id"]),
            "evidence_kind": "azure-research",
        }
        base = {"question_id": qid, "question": question}
        context = {**base, "evidence": projection}
        for schema, operation, system, message in [
            (Plan, "plan", DEPLOYED_PLAN_PROMPT, base),
            (Draft, "answer", ANSWER_PROMPT, context),
            (Draft, "repair", REPAIR_PROMPT, {**context, "repair_requested": True}),
        ]:
            try:
                await generator.generate(
                    schema,
                    operation=operation,
                    system=system,
                    context=message,
                    timeout_seconds=1,
                    max_tokens=500 if operation == "plan" else 240,
                )
            except Captured:
                pass
    if len(grants) != 8:
        raise ValueError("incomplete policy")
    write_policy()
    (output / "questions.json").write_text(json.dumps(registry))
    print(
        json.dumps(
            {
                "snapshot": str(snapshot["id"]),
                "hash": snapshot["payload_sha256"],
                "verified_boxes": 553,
                "exact_grants": len(grants),
                "research_index": index_id,
                "research_corpus": corpus_id,
            }
        )
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("output", type=Path)
    asyncio.run(prepare(parser.parse_args().output))
