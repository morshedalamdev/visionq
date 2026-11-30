"""Bounded structured generation through an authorized model route."""

from __future__ import annotations

import json
import os
from collections.abc import Callable
from dataclasses import dataclass
from typing import TypeVar

import httpx
from pydantic import BaseModel

from model_client.authorization import (
    authorize_from_environment,
    request_bytes,
)

AnswerModel = TypeVar("AnswerModel", bound=BaseModel)

# Arguments: endpoint, operation, exact serialized request body.
AuthorizeRequest = Callable[[str, str, bytes], None]

MAX_REQUEST_BYTES = 32 * 1024
MAX_RESPONSE_BYTES = 64 * 1024


class GenerationError(RuntimeError):
    """Sanitized message; raw content is retained only for local audit storage."""

    def __init__(self, message: str, raw_content: str | None = None):
        super().__init__(message)
        self.raw_content = raw_content


@dataclass(frozen=True)
class GenerationResult:
    model: str
    revision: str
    raw_content: str
    parsed: BaseModel
    finish_reason: str


def schema_instruction(system: str, schema: type[BaseModel]) -> str:
    """Make the constrained output contract visible to the model as instructions."""
    return (
        system
        + "\nReturn JSON matching this schema:\n"
        + json.dumps(
            schema.model_json_schema(),
            ensure_ascii=False,
            allow_nan=False,
            separators=(",", ":"),
        )
    )


class StructuredGenerator:
    def __init__(
        self,
        *,
        base_url: str,
        model: str,
        revision: str,
        authorize: AuthorizeRequest,
        transport: httpx.AsyncBaseTransport | None = None,
    ):
        url = httpx.URL(base_url.rstrip("/") + "/chat/completions")
        if url.scheme not in {"http", "https"} or not url.host:
            raise ValueError("generation endpoint must be an HTTP(S) URL")
        if url.username or url.password or url.query or url.fragment:
            raise ValueError("generation endpoint contains unsupported components")
        if not model.strip() or not revision.strip():
            raise ValueError("model and revision are required")

        self.endpoint = str(url)
        self.model = model
        self.revision = revision
        self.authorize = authorize
        self.transport = transport

    async def generate(
        self,
        schema: type[AnswerModel],
        *,
        operation: str,
        system: str,
        context: dict,
        timeout_seconds: float,
        max_tokens: int = 500,
    ) -> GenerationResult:
        if operation not in {"plan", "answer", "repair"}:
            raise ValueError("unsupported generation operation")
        if not 0 < timeout_seconds <= 120:
            raise ValueError("timeout must fit the question budget")
        if not 1 <= max_tokens <= 500:
            raise ValueError("generation token limit is out of bounds")

        payload = {
            "model": self.model,
            "temperature": 0,
            "max_tokens": max_tokens,
            "messages": [
                {"role": "system", "content": schema_instruction(system, schema)},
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
            "structured_outputs": {"json": schema.model_json_schema()},
        }
        body = request_bytes(payload)
        if len(body) > MAX_REQUEST_BYTES:
            raise GenerationError("generation context exceeds request limit")

        # Fail before opening a connection. This runs for every invocation,
        # including planning and repair.
        self.authorize(self.endpoint, operation, body)

        response_bytes = bytearray()
        try:
            async with httpx.AsyncClient(
                trust_env=False,
                follow_redirects=False,
                timeout=timeout_seconds,
                transport=self.transport,
            ) as client:
                async with client.stream(
                    "POST",
                    self.endpoint,
                    content=body,
                    headers={"Content-Type": "application/json"},
                ) as response:
                    if response.status_code != 200:
                        raise GenerationError("generation service rejected request")
                    async for chunk in response.aiter_bytes():
                        response_bytes.extend(chunk)
                        if len(response_bytes) > MAX_RESPONSE_BYTES:
                            raise GenerationError(
                                "generation response exceeds size limit"
                            )
        except httpx.HTTPError:
            raise GenerationError("generation transport failed") from None

        return self._decode(schema, bytes(response_bytes))

    def _decode(
        self,
        schema: type[AnswerModel],
        response_bytes: bytes,
    ) -> GenerationResult:
        raw_content = None
        try:
            payload = json.loads(response_bytes)
            if not isinstance(payload, dict):
                raise ValueError("invalid response envelope")
            if payload.get("model") != self.model:
                raise ValueError("unexpected model")

            choices = payload.get("choices")
            if not isinstance(choices, list) or len(choices) != 1:
                raise ValueError("expected exactly one choice")
            choice = choices[0]
            if not isinstance(choice, dict):
                raise ValueError("invalid choice")
            message = choice.get("message")
            if not isinstance(message, dict):
                raise ValueError("invalid message")
            raw_content = message.get("content")
            if not isinstance(raw_content, str) or not raw_content.strip():
                raise ValueError("missing structured content")
            if choice.get("finish_reason") != "stop":
                raise ValueError("generation did not finish normally")
            parsed = schema.model_validate_json(raw_content)
        except (ValueError, TypeError, KeyError):
            raise GenerationError(
                "generation response failed validation",
                raw_content if isinstance(raw_content, str) else None,
            ) from None

        return GenerationResult(
            model=self.model,
            revision=self.revision,
            raw_content=raw_content,
            parsed=parsed,
            finish_reason="stop",
        )


def generation_from_environment() -> StructuredGenerator:
    required = (
        "VLLM_GENERATION_BASE_URL",
        "VLLM_GENERATION_MODEL",
        "VLLM_GENERATION_REVISION",
    )
    if any(not os.environ.get(name) for name in required):
        raise ValueError("generation configuration is incomplete")

    return StructuredGenerator(
        base_url=os.environ["VLLM_GENERATION_BASE_URL"],
        model=os.environ["VLLM_GENERATION_MODEL"],
        revision=os.environ["VLLM_GENERATION_REVISION"],
        authorize=authorize_from_environment,
    )
