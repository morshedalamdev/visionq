"""Approved application-only dynamic contexts; never authorize detector facts."""

import hashlib
import json
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from model_client.authorization import AuthorizationDenied, canonical_endpoint


class Policy(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    format: Literal["visionq-application-projection-v1"]
    scope: Literal["application-only"]
    generation_endpoint: str
    generation_model: str
    embedding_endpoint: str
    embedding_model: str
    query_prefix: str
    document_prefix: str
    # Trusted local registry, constructed from the rights-approved corpus only.
    questions: dict[str, str]
    passages: dict[str, str]  # chunk ID -> SHA-256 of exact approved text
    document_text_hashes: list[str]
    prompt_hashes: dict[str, str]
    schema_hashes: dict[str, str]
    review_reference: str = Field(min_length=1)


def sha(value: str) -> str:
    return hashlib.sha256(value.encode()).hexdigest()


def schema_sha(value: dict) -> str:
    return sha(json.dumps(value, sort_keys=True, separators=(",", ":")))


def authorize_projection(endpoint: str, operation: str, body: bytes, path: Path):
    try:
        if not path.is_absolute() or len(body) > 32768:
            raise ValueError("invalid policy path or request size")
        with path.open("rb") as handle:
            raw = handle.read(262145)
        if len(raw) > 262144:
            raise ValueError("oversized policy")
        policy = Policy.model_validate_json(raw)
        payload = json.loads(body)
        if operation in {"embed_queries", "embed_documents"}:
            if set(payload) != {"model", "input"}:
                raise ValueError("unexpected embedding field")
            if (
                canonical_endpoint(endpoint)
                != canonical_endpoint(policy.embedding_endpoint)
                or payload["model"] != policy.embedding_model
            ):
                raise ValueError("embedding route mismatch")
            texts = payload["input"]
            if not isinstance(texts, list) or not 1 <= len(texts) <= 32:
                raise ValueError("invalid embedding batch")
            for item in texts:
                if not isinstance(item, str):
                    raise ValueError("invalid embedding text")
                if operation == "embed_queries":
                    if item not in [
                        policy.query_prefix + q for q in policy.questions.values()
                    ]:
                        raise ValueError("unapproved query")
                else:
                    if (
                        not item.startswith(policy.document_prefix)
                        or sha(item[len(policy.document_prefix) :])
                        not in policy.document_text_hashes
                    ):
                        raise ValueError("unapproved document")
            return
        if operation not in {"plan", "answer", "repair"}:
            raise ValueError("invalid operation")
        if (
            canonical_endpoint(endpoint)
            != canonical_endpoint(policy.generation_endpoint)
            or payload["model"] != policy.generation_model
        ):
            raise ValueError("generation route mismatch")
        if (
            set(payload)
            != {"model", "temperature", "max_tokens", "messages", "structured_outputs"}
            or payload["temperature"] != 0
            or type(payload["max_tokens"]) is not int
            or not 1 <= payload["max_tokens"] <= 500
        ):
            raise ValueError("unexpected generation envelope")
        messages = payload["messages"]
        if (
            len(messages) != 2
            or set(messages[0]) != {"role", "content"}
            or set(messages[1]) != {"role", "content"}
            or messages[0]["role"] != "system"
            or messages[1]["role"] != "user"
        ):
            raise ValueError("unexpected messages")
        if (
            sha(messages[0]["content"]) != policy.prompt_hashes[operation]
            or set(payload["structured_outputs"]) != {"json"}
            or schema_sha(payload["structured_outputs"]["json"])
            != policy.schema_hashes[operation]
        ):
            raise ValueError("prompt/schema not approved")
        context = json.loads(messages[1]["content"])
        expected = {"question_id", "question"}
        if operation != "plan":
            expected.add("evidence")
        if operation == "repair":
            expected.add("repair_requested")
            if context.get("repair_requested") is not True:
                raise ValueError("invalid repair context")
        if (
            set(context) != expected
            or not isinstance(context.get("question_id"), str)
            or context["question_id"] not in policy.questions
            or not isinstance(context.get("question"), str)
            or policy.questions[context["question_id"]] != context["question"]
        ):
            raise ValueError("unapproved question or fields")
        if operation != "plan":
            evidence = context["evidence"]
            if (
                set(evidence) != {"evidence_kind", "facts", "passages"}
                or evidence["evidence_kind"] != "application-only"
                or evidence["facts"] != []
            ):
                raise ValueError("restricted evidence")
            passages = evidence["passages"]
            if not isinstance(passages, list) or len(passages) > 4:
                raise ValueError("unbounded passages")
            seen = set()
            for item in passages:
                if (
                    set(item) != {"reference", "text"}
                    or item["reference"] in seen
                    or len(item["text"]) > 4000
                    or policy.passages.get(item["reference"]) != sha(item["text"])
                ):
                    raise ValueError("unapproved passage")
                seen.add(item["reference"])
    except (OSError, ValueError, TypeError, KeyError, IndexError, AttributeError):
        raise AuthorizationDenied(
            "application-only projection is not authorized"
        ) from None
