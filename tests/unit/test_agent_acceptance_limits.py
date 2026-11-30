import asyncio
from types import SimpleNamespace

import pytest
from test_agent_service import Store

from agent.contracts import Bundle, Draft, Plan
from agent.service import AgentRunner
from model_client.generation import (
    GenerationError,
    GenerationResult,
    StructuredGenerator,
)


def test_deadline_during_repair_preserves_supported_original(monkeypatch):
    real_timeout = asyncio.timeout
    monkeypatch.setattr(
        "agent.service.asyncio", SimpleNamespace(timeout=lambda _: real_timeout(0.02))
    )
    fact = {
        "reference": "n",
        "metric_name": "count",
        "value": 3,
        "unit": "images",
        "basis": {},
    }
    bundle = Bundle(
        snapshot_id="s",
        snapshot_sha256="a" * 64,
        evidence_kind="development-fixture",
        facts=[fact],
        passages=[],
        trace=[],
    )

    async def collect(*args):
        return bundle

    monkeypatch.setattr("agent.service.collect", collect)
    calls = []

    class Generator:
        async def generate(self, schema, **kwargs):
            calls.append(kwargs["operation"])
            if schema is Plan:
                parsed = Plan(calls=[])
            elif kwargs["operation"] == "repair":
                await asyncio.sleep(1)
                raise AssertionError("deadline not enforced")
            else:
                parsed = Draft(
                    status="answered",
                    numeric_claims=[fact, {**fact, "reference": "wrong", "value": 999}],
                    document_claims=[],
                    limitations=[],
                )
            return GenerationResult(
                "fixture", "1", parsed.model_dump_json(), parsed, "stop"
            )

    result = asyncio.run(
        AgentRunner(Generator(), None, Store()).run(
            {}, "q", "question", "development-fixture"
        )
    )
    assert calls == ["plan", "answer", "repair"]
    assert result["stages"]["final"]["status"] == "partial"
    assert result["stages"]["final"]["numeric_claims"][0]["value"] == 3


def test_oversized_generation_never_reaches_authorization_or_transport():
    def forbidden(*args):
        raise AssertionError("must fail before authorization")

    generator = StructuredGenerator(
        base_url="http://invalid/v1", model="fixture", revision="1", authorize=forbidden
    )
    with pytest.raises(GenerationError, match="request limit"):
        asyncio.run(
            generator.generate(
                Plan,
                operation="plan",
                system="prompt",
                context={"question": "a" * 40000},
                timeout_seconds=1,
            )
        )
