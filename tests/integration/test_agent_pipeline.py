import asyncio

from fastapi.testclient import TestClient
from mcp_support import (
    analytics_scope,
    build_corpus,
    build_inference_scope,
    prediction,
    run_scope,
)
from test_mcp_server import serve

from agent.contracts import Draft, Plan
from agent.service import AgentRunner
from agent.store import AgentStore
from agent.tools import MCPClient, collect
from analytics.service import capture_context_snapshot
from api.main import create_app
from mcp_server.config import MCPSettings
from mcp_server.server import create_mcp_app
from model_client.generation import GenerationResult
from retrieval.embeddings import DeterministicEmbeddingBackend
from retrieval.service import build_index


def test_actual_agent_tools_and_reopened_api(postgres_engine, tmp_path):
    fixture = build_inference_scope(postgres_engine, tmp_path, "agent")
    left = run_scope(fixture, "cpu", lambda *args: [])
    right = run_scope(fixture, "mps", prediction)
    backend = DeterministicEmbeddingBackend()
    manifest = build_corpus(tmp_path)
    indexed = build_index(postgres_engine, manifest, backend, manifest.parent)
    snapshot = capture_context_snapshot(
        postgres_engine,
        [
            ("left", analytics_scope(fixture, left)),
            ("right", analytics_scope(fixture, right)),
        ],
        ["batch_image_count"],
        indexed["corpus_id"],
        indexed["index"]["id"],
    )
    token = "agent-integration-token-24-characters"
    app = create_mcp_app(postgres_engine, backend, MCPSettings(token=token))

    class Generator:
        async def generate(self, schema, **kwargs):
            if schema is Plan:
                parsed = Plan(
                    calls=[{"tool": "get_batch_metrics"}, {"tool": "search_documents"}]
                )
            else:
                context = kwargs["context"]["evidence"]
                parsed = Draft(
                    status="answered",
                    numeric_claims=context["facts"],
                    document_claims=[
                        {"reference": x["reference"], "excerpt": x["text"]}
                        for x in context["passages"]
                    ],
                    limitations=[],
                )
            return GenerationResult(
                "deterministic-development",
                "1",
                parsed.model_dump_json(),
                parsed,
                "stop",
            )

    async def run():
        async with serve(app) as url:
            client = MCPClient(url, token)
            # Exercise all five tool selections through the actual transport.
            for tool in (
                "get_batch_metrics",
                "compare_batches",
                "get_quality_report",
                "get_run_provenance",
                "search_documents",
            ):
                await collect(
                    snapshot,
                    Plan(calls=[{"tool": tool}]),
                    "metrics",
                    client,
                    "development-fixture",
                )
            return await AgentRunner(
                Generator(), client, AgentStore(postgres_engine)
            ).run(snapshot, "dev-metrics", "metrics", "development-fixture")

    answer = asyncio.run(run())
    assert answer["stages"]["final"]["status"] == "answered"
    headers = {"Authorization": "Bearer secret"}
    with TestClient(
        create_app(engine=postgres_engine, analytics_api_token="secret")
    ) as client:
        first = client.get(f"/agent/answers/{answer['id']}", headers=headers)
        assert first.status_code == 200
    postgres_engine.dispose()
    with TestClient(
        create_app(engine=postgres_engine, analytics_api_token="secret")
    ) as client:
        second = client.get(f"/agent/answers/{answer['id']}", headers=headers)
        assert second.json() == first.json()
        assert client.get("/agent/answers", headers=headers).json()["items"]
