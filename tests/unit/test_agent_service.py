import asyncio

import pytest

from agent.contracts import Bundle, Draft, Plan
from agent.service import AgentRunner
from model_client.generation import GenerationResult


class Store:
    def __init__(self):
        self.stages = {}
        self.payload = None

    def begin(self, payload):
        self.payload = payload
        return "id"

    def append(self, answer_id, stage, payload):
        assert stage not in self.stages
        self.stages[stage] = payload

    def read(self, answer_id):
        return {"stages": self.stages, "evidence": self.payload}


@pytest.mark.parametrize("fail_commit", [False, True])
def test_commit_before_generation_and_one_repair(monkeypatch, fail_commit):
    store = Store()
    calls = []
    fact = {
        "reference": "n0",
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
    if fail_commit:

        def fail(payload):
            raise RuntimeError("commit failed")

        store.begin = fail

    class Generator:
        async def generate(self, schema, **kwargs):
            calls.append(kwargs["operation"])
            if schema is Plan:
                parsed = Plan(calls=[])
            else:
                assert store.payload is not None
                if kwargs["operation"] == "repair":
                    raise RuntimeError("model unavailable")
                parsed = Draft(
                    status="answered",
                    numeric_claims=[fact, {**fact, "reference": "bad", "value": 999}],
                    document_claims=[],
                    limitations=[],
                )
            return GenerationResult(
                "fixture", "1", parsed.model_dump_json(), parsed, "stop"
            )

    run = AgentRunner(Generator(), None, store).run(
        {}, "q", "question", "development-fixture"
    )
    if fail_commit:
        with pytest.raises(RuntimeError):
            asyncio.run(run)
        assert calls == ["plan"]
    else:
        result = asyncio.run(run)
        assert calls == ["plan", "answer", "repair"]
        assert result["stages"]["final"]["status"] == "partial"
        assert (
            result["stages"]["original"]["draft"]["numeric_claims"][1]["value"] == 999
        )


def test_malformed_original_is_retained_and_abstained(monkeypatch):
    from model_client.generation import GenerationError

    store = Store()
    bundle = Bundle(
        snapshot_id="s",
        snapshot_sha256="a" * 64,
        evidence_kind="development-fixture",
        facts=[],
        passages=[],
        trace=[],
    )

    async def collect(*args):
        return bundle

    monkeypatch.setattr("agent.service.collect", collect)

    class Generator:
        async def generate(self, schema, **kwargs):
            if schema is Plan:
                return GenerationResult(
                    "fixture", "1", '{"calls":[]}', Plan(calls=[]), "stop"
                )
            raise GenerationError("invalid JSON", "not valid JSON")

    result = asyncio.run(
        AgentRunner(Generator(), None, store).run(
            {}, "q", "question", "development-fixture"
        )
    )
    assert result["stages"]["original"]["raw_content"] == "not valid JSON"
    assert result["stages"]["final"]["status"] == "abstained"


def test_application_route_rejects_detector_tools_before_transport():
    class Generator:
        async def generate(self, schema, **kwargs):
            return GenerationResult(
                "fixture",
                "1",
                "plan",
                Plan(calls=[{"tool": "get_batch_metrics"}]),
                "stop",
            )

    store = Store()
    with pytest.raises(ValueError, match="detector tools"):
        asyncio.run(
            AgentRunner(Generator(), None, store).run(
                {}, "q", "question", "application-only"
            )
        )
    assert store.payload is None
