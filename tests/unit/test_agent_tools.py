import asyncio

import pytest

from agent.contracts import Plan
from agent.tools import arguments_for, collect

SNAPSHOT = {
    "id": "snapshot",
    "payload_sha256": "a" * 64,
    "payload": {
        "scope_set": [
            {
                "role": "primary",
                "evidence": {
                    "scope": {
                        "batch_id": "batch",
                        "inference_run_id": "run",
                        "dataset_version_id": "dataset",
                    },
                    "metrics": [],
                },
            }
        ]
    },
}


def test_scope_is_server_derived():
    args = arguments_for(SNAPSHOT, "get_batch_metrics", "question")
    assert args["batch_id"] == "batch"
    assert args["inference_run_id"] == "run"
    with pytest.raises(ValueError):
        arguments_for(SNAPSHOT, "compare_batches", "question")


def test_invalid_plan_fails_before_any_transport():
    class Client:
        async def call(self, *args):
            raise AssertionError("must not call")

    for calls in [[{"tool": "search_documents"}], [{"tool": "get_batch_metrics"}] * 2]:
        with pytest.raises(ValueError):
            asyncio.run(
                collect(
                    SNAPSHOT,
                    Plan(calls=calls),
                    "question",
                    Client(),
                    "development-fixture",
                )
            )


def test_planner_prompt_requires_distinct_tools():
    from agent.service import PLAN_PROMPT

    assert "Never repeat a tool" in PLAN_PROMPT
    assert "exactly one search_documents call" in PLAN_PROMPT


def test_mcp_task_group_failure_is_sanitized(monkeypatch):
    from agent.tools import MCPClient

    async def fail(*args):
        raise ExceptionGroup("transport detail", [ValueError("private detail")])

    client = MCPClient("http://invalid/mcp", "test")
    monkeypatch.setattr(client, "_call", fail)
    with pytest.raises(ValueError, match="^MCP request failed$"):
        asyncio.run(client.call("search_documents", {}))
