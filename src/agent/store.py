"""Committed evidence precedes immutable model output stages."""

from __future__ import annotations

import json
from uuid import uuid4

from sqlalchemy import text

from analytics.metrics import content_sha256


class AgentStore:
    def __init__(self, engine):
        self.engine = engine

    def begin(self, payload: dict) -> str:
        answer_id = str(uuid4())
        with self.engine.begin() as conn:
            conn.execute(
                text(
                    "INSERT INTO agent_evidence(id,payload,sha256) VALUES (:id,CAST(:payload AS jsonb),:sha)"
                ),
                {
                    "id": answer_id,
                    "payload": json.dumps(payload, allow_nan=False),
                    "sha": content_sha256(payload),
                },
            )
        return answer_id

    def append(self, answer_id: str, stage: str, payload: dict):
        if stage not in {"original", "repair", "final"}:
            raise ValueError("invalid answer stage")
        with self.engine.begin() as conn:
            conn.execute(
                text(
                    "INSERT INTO agent_answer_stages(answer_id,stage,payload,sha256) VALUES (:id,:stage,CAST(:payload AS jsonb),:sha)"
                ),
                {
                    "id": answer_id,
                    "stage": stage,
                    "payload": json.dumps(payload, allow_nan=False),
                    "sha": content_sha256(payload),
                },
            )

    def read(self, answer_id: str) -> dict:
        with self.engine.connect() as conn:
            row = (
                conn.execute(
                    text("SELECT payload,sha256 FROM agent_evidence WHERE id=:id"),
                    {"id": answer_id},
                )
                .mappings()
                .one_or_none()
            )
            if row is None:
                raise LookupError("answer not found")
            stages = (
                conn.execute(
                    text(
                        "SELECT stage,payload,sha256 FROM agent_answer_stages WHERE answer_id=:id"
                    ),
                    {"id": answer_id},
                )
                .mappings()
                .all()
            )
        for item in [row, *stages]:
            if content_sha256(item["payload"]) != item["sha256"]:
                raise ValueError("saved answer integrity failure")
        return {
            "id": answer_id,
            "evidence": row["payload"],
            "evidence_sha256": row["sha256"],
            "stages": {item["stage"]: item["payload"] for item in stages},
        }

    def list(self, limit: int = 50) -> list[dict]:
        with self.engine.connect() as conn:
            rows = (
                conn.execute(
                    text(
                        """SELECT e.id,e.created_at,e.payload->>'question' AS question,
                        f.payload->>'status' AS status FROM agent_evidence e
                        LEFT JOIN agent_answer_stages f ON f.answer_id=e.id AND f.stage='final'
                        ORDER BY e.created_at DESC,e.id LIMIT :limit"""
                    ),
                    {"limit": min(max(limit, 1), 100)},
                )
                .mappings()
                .all()
            )
        return [
            {
                "id": str(row["id"]),
                "created_at": row["created_at"].isoformat(),
                "question": row["question"],
                "status": row["status"],
            }
            for row in rows
        ]
