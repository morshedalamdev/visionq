"""Generation boundary checks without external model requests."""

import asyncio

import httpx
import pytest
from pydantic import BaseModel, ConfigDict

from model_client.generation import GenerationError, StructuredGenerator


class Output(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    value: int


def test_authorization_denial_prevents_transport():
    calls = []

    def deny(endpoint, operation, body):
        raise PermissionError("route not authorized")

    def handler(request):
        calls.append(request)
        return httpx.Response(500)

    generator = StructuredGenerator(
        base_url="http://model.invalid/v1",
        model="test-model",
        revision="test-revision",
        authorize=deny,
        transport=httpx.MockTransport(handler),
    )

    with pytest.raises(PermissionError):
        asyncio.run(
            generator.generate(
                Output,
                operation="answer",
                system="Return structured data.",
                context={"question": "Development fixture"},
                timeout_seconds=5,
            )
        )
    assert calls == []


@pytest.mark.parametrize("operation", ["plan", "answer", "repair"])
def test_every_operation_authorizes_exact_body(operation):
    authorized = []

    def authorize(endpoint, selected_operation, body):
        authorized.append((endpoint, selected_operation, body))

    def handler(request):
        assert authorized == [(str(request.url), operation, request.content)]
        return httpx.Response(
            200,
            json={
                "model": "test-model",
                "choices": [
                    {
                        "finish_reason": "stop",
                        "message": {"content": '{ "value": 3 }'},
                    }
                ],
            },
        )

    generator = StructuredGenerator(
        base_url="http://model.invalid/v1",
        model="test-model",
        revision="test-revision",
        authorize=authorize,
        transport=httpx.MockTransport(handler),
    )
    result = asyncio.run(
        generator.generate(
            Output,
            operation=operation,
            system="Return structured data.",
            context={"question": "Development fixture"},
            timeout_seconds=5,
        )
    )
    assert result.raw_content == '{ "value": 3 }'
    assert result.parsed == Output(value=3)
    assert result.revision == "test-revision"


@pytest.mark.parametrize(
    ("model", "finish_reason", "content"),
    [
        ("wrong-model", "stop", '{"value":3}'),
        ("test-model", "length", '{"value":3}'),
        ("test-model", "stop", '{"value":"3"}'),
        ("test-model", "stop", '{"value":3,"extra":true}'),
        ("test-model", "stop", "not JSON"),
    ],
)
def test_invalid_output_fails_closed(model, finish_reason, content):
    def handler(request):
        return httpx.Response(
            200,
            json={
                "model": model,
                "choices": [
                    {
                        "finish_reason": finish_reason,
                        "message": {"content": content},
                    }
                ],
            },
        )

    generator = StructuredGenerator(
        base_url="http://model.invalid/v1",
        model="test-model",
        revision="test-revision",
        authorize=lambda endpoint, operation, body: None,
        transport=httpx.MockTransport(handler),
    )
    with pytest.raises(GenerationError):
        asyncio.run(
            generator.generate(
                Output,
                operation="answer",
                system="Return structured data.",
                context={},
                timeout_seconds=5,
            )
        )


def test_schema_is_visible_in_model_instructions():
    from model_client.generation import schema_instruction

    rendered = schema_instruction("Return structured data.", Output)
    assert rendered.startswith("Return structured data.")
    assert '"required":["value"]' in rendered


def test_truncated_content_is_preserved_for_local_audit():
    generator = StructuredGenerator(
        base_url="http://model.invalid/v1",
        model="test-model",
        revision="1",
        authorize=lambda *args: None,
    )
    import json

    payload = {
        "model": "test-model",
        "choices": [{"finish_reason": "length", "message": {"content": '{"value":'}}],
    }
    with pytest.raises(GenerationError) as failure:
        generator._decode(Output, json.dumps(payload).encode())
    assert failure.value.raw_content == '{"value":'
