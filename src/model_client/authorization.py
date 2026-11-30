"""Server-owned, exact-request authorization for model transport."""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
from typing import Literal

import httpx
from pydantic import BaseModel, ConfigDict, Field

Operation = Literal[
    "plan",
    "answer",
    "repair",
    "embed_documents",
    "embed_queries",
]

MAX_POLICY_BYTES = 256 * 1024
MAX_MODEL_REQUEST_BYTES = 256 * 1024


class AuthorizationDenied(ValueError):
    """Sanitized denial without including request contents."""


class RequestGrant(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    endpoint: str = Field(min_length=1, max_length=2048)
    model: str = Field(min_length=1, max_length=512)
    operation: Operation
    body_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    review_reference: str = Field(min_length=1, max_length=512)


class ModelPolicy(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    format: Literal["visionq-model-policy-v1"]
    scope: Literal["application-only", "private-azure-research"]
    grants: list[RequestGrant] = Field(max_length=1000)


def request_bytes(payload: dict) -> bytes:
    return json.dumps(
        payload,
        ensure_ascii=False,
        allow_nan=False,
        separators=(",", ":"),
    ).encode("utf-8")


def request_sha256(body: bytes) -> str:
    return hashlib.sha256(body).hexdigest()


def canonical_endpoint(value: str) -> str:
    try:
        url = httpx.URL(value)
    except (httpx.InvalidURL, TypeError, ValueError):
        raise AuthorizationDenied("invalid model endpoint") from None
    if (
        url.scheme not in {"http", "https"}
        or not url.host
        or url.username
        or url.password
        or url.query
        or url.fragment
    ):
        raise AuthorizationDenied("invalid model endpoint")
    return str(url)


class FileRequestAuthorizer:
    def __init__(self, path: Path):
        if not path.is_absolute():
            raise ValueError("model policy path must be absolute")
        self.path = path

    def __call__(self, endpoint: str, operation: str, body: bytes) -> None:
        if not body or len(body) > MAX_MODEL_REQUEST_BYTES:
            raise AuthorizationDenied("model request size is not authorized")

        try:
            with self.path.open("rb") as handle:
                raw = handle.read(MAX_POLICY_BYTES + 1)
            if len(raw) > MAX_POLICY_BYTES:
                raise ValueError("oversized policy")
            policy = ModelPolicy.model_validate_json(raw)
            payload = json.loads(body)
            if not isinstance(payload, dict):
                raise ValueError("invalid request")
            model = payload.get("model")
            if not isinstance(model, str) or not model:
                raise ValueError("missing model")
        except (OSError, ValueError, TypeError):
            raise AuthorizationDenied(
                "model authorization configuration or request is invalid"
            ) from None

        selected_endpoint = canonical_endpoint(endpoint)
        digest = request_sha256(body)

        for grant in policy.grants:
            if (
                canonical_endpoint(grant.endpoint) == selected_endpoint
                and grant.operation == operation
                and grant.model == model
                and grant.body_sha256 == digest
            ):
                return

        raise AuthorizationDenied("model request is not authorized")


def authorize_from_environment(
    endpoint: str,
    operation: str,
    body: bytes,
) -> None:
    configured = os.environ.get("VISIONQ_MODEL_POLICY_PATH")
    if configured:
        path = Path(configured)
        if not path.is_absolute():
            raise AuthorizationDenied("model authorization policy path is invalid")
        try:
            FileRequestAuthorizer(path)(endpoint, operation, body)
            return
        except AuthorizationDenied:
            if not os.environ.get("VISIONQ_APPLICATION_PROJECTION_POLICY"):
                raise
    projection = os.environ.get("VISIONQ_APPLICATION_PROJECTION_POLICY")
    if projection:
        from model_client.projection_policy import authorize_projection

        authorize_projection(endpoint, operation, body, Path(projection))
        return
    raise AuthorizationDenied("model authorization policy is not configured")
