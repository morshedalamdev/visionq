"""Authenticated agent runs and immutable saved history."""

import json
import os
from pathlib import Path
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.exc import SQLAlchemyError

from agent.service import AgentRunner
from agent.store import AgentStore
from agent.tools import MCPClient
from analytics.service import read_snapshot
from api.analytics import require_evidence
from model_client.generation import generation_from_environment

router = APIRouter(
    prefix="/agent", tags=["agent"], dependencies=[Depends(require_evidence)]
)


class AgentRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    question_id: str = Field(min_length=1, max_length=128)


def configuration():
    path = os.environ.get("VISIONQ_AGENT_CONFIG")
    if not path:
        raise HTTPException(503, "agent is not configured")
    try:
        with Path(path).open("rb") as handle:
            raw = handle.read(65537)
        if len(raw) > 65536:
            raise ValueError("oversized configuration")
        config = json.loads(raw)
        if config["evidence_kind"] not in {
            "application-only",
            "development-fixture",
            "restricted-local",
        }:
            raise ValueError("invalid evidence kind")
        for item in config["questions"].values():
            if item.get("evidence_kind", config["evidence_kind"]) not in {
                config["evidence_kind"],
                "azure-research",
            }:
                raise ValueError("invalid question scope")
        return config
    except (OSError, ValueError, KeyError, TypeError):
        raise HTTPException(503, "agent configuration is invalid") from None


@router.get("/questions")
def questions():
    config = configuration()
    return {
        "evidence_kind": config["evidence_kind"],
        "questions": [
            {
                "id": key,
                "question": value["question"],
                "evidence_kind": value.get("evidence_kind", config["evidence_kind"]),
            }
            for key, value in config["questions"].items()
        ],
    }


@router.post("/answers")
async def answer(body: AgentRequest, request: Request):
    config = configuration()
    item = config["questions"].get(body.question_id)
    if item is None:
        raise HTTPException(422, "unknown development question")
    try:
        snapshot = read_snapshot(
            request.app.state.engine, str(UUID(item["snapshot_id"]))
        )
        runner = AgentRunner(
            generation_from_environment(),
            MCPClient(os.environ["VISIONQ_MCP_URL"], os.environ["VISIONQ_MCP_TOKEN"]),
            AgentStore(request.app.state.engine),
        )
        return await runner.run(
            snapshot,
            body.question_id,
            item["question"],
            item.get("evidence_kind", config["evidence_kind"]),
        )
    except (ValueError, RuntimeError, KeyError, SQLAlchemyError, TimeoutError):
        raise HTTPException(
            503, "agent unavailable; no unsupported answer returned"
        ) from None


@router.get("/answers")
def history(request: Request):
    try:
        return {"items": AgentStore(request.app.state.engine).list()}
    except SQLAlchemyError:
        raise HTTPException(503, "answer storage unavailable") from None


@router.get("/answers/{answer_id}")
def saved(answer_id: UUID, request: Request):
    try:
        return AgentStore(request.app.state.engine).read(str(answer_id))
    except LookupError:
        raise HTTPException(404, "answer not found") from None
    except (ValueError, SQLAlchemyError):
        raise HTTPException(503, "saved answer unavailable or corrupt") from None
