"""Exact-request model authorization with no external transport."""

import asyncio
import json

import httpx
import pytest
from pydantic import BaseModel

from model_client.authorization import (
    AuthorizationDenied,
    FileRequestAuthorizer,
    authorize_from_environment,
    request_bytes,
    request_sha256,
)
from model_client.generation import (
    StructuredGenerator,
    generation_from_environment,
    schema_instruction,
)
from retrieval.embeddings import (
    EmbeddingServiceError,
    OpenAICompatibleEmbeddingBackend,
)

ENDPOINT = "http://model.invalid/v1/embeddings"


def write_policy(path, body, operation="embed_queries", endpoint=ENDPOINT):
    path.write_text(
        json.dumps(
            {
                "format": "visionq-model-policy-v1",
                "scope": "application-only",
                "grants": [
                    {
                        "endpoint": endpoint,
                        "model": "fixture",
                        "operation": operation,
                        "body_sha256": request_sha256(body),
                        "review_reference": "synthetic unit test; no real authorization",
                    }
                ],
            }
        ),
        encoding="utf-8",
    )


def test_exact_grant_and_revocation(tmp_path):
    path = tmp_path / "policy.json"
    body = request_bytes({"model": "fixture", "input": ["generic question"]})
    write_policy(path, body)
    authorize = FileRequestAuthorizer(path)

    authorize(ENDPOINT, "embed_queries", body)

    path.write_text(
        json.dumps(
            {
                "format": "visionq-model-policy-v1",
                "scope": "application-only",
                "grants": [],
            }
        ),
        encoding="utf-8",
    )
    with pytest.raises(AuthorizationDenied):
        authorize(ENDPOINT, "embed_queries", body)


@pytest.mark.parametrize("change", ["body", "model", "endpoint", "operation"])
def test_changed_request_denied(tmp_path, change):
    path = tmp_path / "policy.json"
    payload = {"model": "fixture", "input": ["generic question"]}
    body = request_bytes(payload)
    write_policy(path, body)
    endpoint = ENDPOINT
    operation = "embed_queries"

    if change == "body":
        payload["input"] = ["unapproved content"]
        body = request_bytes(payload)
    elif change == "model":
        payload["model"] = "other"
        body = request_bytes(payload)
    elif change == "endpoint":
        endpoint = "http://127.0.0.1:18081/v1/embeddings"
    else:
        operation = "embed_documents"

    with pytest.raises(AuthorizationDenied):
        FileRequestAuthorizer(path)(endpoint, operation, body)


@pytest.mark.parametrize(
    "raw",
    [
        None,
        "not JSON",
        '{"format":"visionq-model-policy-v1","scope":"detector","grants":[]}',
        '{"format":"visionq-model-policy-v1","scope":"application-only",'
        '"grants":[],"allow_all":true}',
    ],
)
def test_missing_or_invalid_policy_denied(tmp_path, raw):
    path = tmp_path / "policy.json"
    if raw is not None:
        path.write_text(raw, encoding="utf-8")
    with pytest.raises(AuthorizationDenied):
        FileRequestAuthorizer(path)(
            ENDPOINT,
            "embed_queries",
            request_bytes({"model": "fixture", "input": ["text"]}),
        )


def test_environment_configuration_fails_closed(monkeypatch):
    monkeypatch.delenv("VISIONQ_MODEL_POLICY_PATH", raising=False)
    with pytest.raises(AuthorizationDenied):
        authorize_from_environment(ENDPOINT, "embed_queries", b"{}")

    monkeypatch.setenv("VISIONQ_MODEL_POLICY_PATH", "relative.json")
    with pytest.raises(AuthorizationDenied):
        authorize_from_environment(ENDPOINT, "embed_queries", b"{}")


@pytest.mark.parametrize(
    ("method", "operation", "prefix"),
    [
        ("embed_queries", "embed_queries", "query: "),
        ("embed_documents", "embed_documents", "document: "),
    ],
)
def test_embedding_authorizes_prefixed_wire_bytes(
    tmp_path, monkeypatch, method, operation, prefix
):
    path = tmp_path / "policy.json"
    body = request_bytes({"model": "fixture", "input": [prefix + "text"]})
    write_policy(path, body, operation)
    calls = []

    def post(url, **kwargs):
        calls.append(url)
        assert kwargs["content"] == body
        assert kwargs["trust_env"] is False
        assert kwargs["follow_redirects"] is False
        return httpx.Response(
            200,
            request=httpx.Request("POST", url),
            json={
                "model": "fixture",
                "data": [{"index": 0, "embedding": [1.0, 0.0]}],
            },
        )

    monkeypatch.setattr("retrieval.embeddings.httpx.post", post)
    backend = OpenAICompatibleEmbeddingBackend(
        "http://model.invalid/v1",
        "fixture",
        "1",
        2,
        query_prefix="query: ",
        document_prefix="document: ",
        authorize=FileRequestAuthorizer(path),
    )
    assert getattr(backend, method)(["text"]) == [[1.0, 0.0]]
    assert calls == [ENDPOINT]

    with pytest.raises(EmbeddingServiceError, match="not authorized"):
        getattr(backend, method)(["changed text"])
    assert calls == [ENDPOINT]


@pytest.mark.parametrize("method", ["embed_queries", "embed_documents"])
def test_default_embedding_policy_denies_before_transport(monkeypatch, method):
    monkeypatch.delenv("VISIONQ_MODEL_POLICY_PATH", raising=False)
    calls = []

    def forbidden_transport(*args, **kwargs):
        calls.append(True)
        raise AssertionError("transport must not be called")

    monkeypatch.setattr("retrieval.embeddings.httpx.post", forbidden_transport)
    backend = OpenAICompatibleEmbeddingBackend(
        "http://127.0.0.1:18081/v1", "fixture", "1", 2
    )
    with pytest.raises(EmbeddingServiceError, match="not authorized"):
        getattr(backend, method)(["unapproved text"])
    assert calls == []


class Output(BaseModel):
    value: int


@pytest.mark.parametrize("operation", ["plan", "answer", "repair"])
def test_generation_policy_checked_each_time(tmp_path, operation):
    endpoint = "http://model.invalid/v1/chat/completions"
    path = tmp_path / "policy.json"
    system = "Return structured data."
    context = {"question": "Generic application question"}
    body = request_bytes(
        {
            "model": "fixture",
            "temperature": 0,
            "max_tokens": 500,
            "messages": [
                {"role": "system", "content": schema_instruction(system, Output)},
                {
                    "role": "user",
                    "content": json.dumps(
                        context,
                        ensure_ascii=False,
                        allow_nan=False,
                        separators=(",", ":"),
                    ),
                },
            ],
            "structured_outputs": {"json": Output.model_json_schema()},
        }
    )
    write_policy(path, body, operation, endpoint)
    calls = []

    def transport(request):
        calls.append(request.content)
        assert request.content == body
        return httpx.Response(
            200,
            json={
                "model": "fixture",
                "choices": [
                    {
                        "finish_reason": "stop",
                        "message": {"content": '{"value":1}'},
                    }
                ],
            },
        )

    generator = StructuredGenerator(
        base_url="http://model.invalid/v1",
        model="fixture",
        revision="1",
        authorize=FileRequestAuthorizer(path),
        transport=httpx.MockTransport(transport),
    )

    async def run():
        return await generator.generate(
            Output,
            operation=operation,
            system=system,
            context=context,
            timeout_seconds=5,
        )

    assert asyncio.run(run()).parsed == Output(value=1)
    path.unlink()
    with pytest.raises(AuthorizationDenied):
        asyncio.run(run())
    assert calls == [body]


def test_generation_factory_uses_server_policy(monkeypatch):
    monkeypatch.setenv("VLLM_GENERATION_BASE_URL", "http://model.invalid/v1")
    monkeypatch.setenv("VLLM_GENERATION_MODEL", "fixture")
    monkeypatch.setenv("VLLM_GENERATION_REVISION", "1")
    generator = generation_from_environment()
    assert generator.authorize is authorize_from_environment
