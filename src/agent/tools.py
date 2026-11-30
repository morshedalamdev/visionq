"""Bounded official MCP calls with server-derived arguments."""

from __future__ import annotations

import asyncio
import hashlib
import json

import httpx2
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client

from agent.contracts import Bundle, Fact, Passage, Plan
from analytics.metrics import content_sha256
from mcp_server.schemas import (
    BatchMetricsResponse,
    CompareBatchesResponse,
    QualityReportResponse,
    RunProvenanceResponse,
    SearchDocumentsResponse,
)

SCHEMAS = {
    "get_batch_metrics": BatchMetricsResponse,
    "compare_batches": CompareBatchesResponse,
    "get_quality_report": QualityReportResponse,
    "get_run_provenance": RunProvenanceResponse,
    "search_documents": SearchDocumentsResponse,
}


class MCPClient:
    def __init__(self, url: str, token: str):
        self.url, self.token = url, token

    async def call(self, name: str, arguments: dict) -> dict:
        try:
            return await self._call(name, arguments)
        except (ExceptionGroup, httpx2.HTTPError, OSError):
            # The SDK wraps tool/transport failures during task-group shutdown.
            # Preserve cancellation, but expose only a bounded application error.
            raise ValueError("MCP request failed") from None

    async def _call(self, name: str, arguments: dict) -> dict:
        async with asyncio.timeout(30):
            async with httpx2.AsyncClient(
                headers={"Authorization": f"Bearer {self.token}"},
                trust_env=False,
                timeout=30,
            ) as transport:
                async with streamable_http_client(
                    self.url, http_client=transport
                ) as streams:
                    async with ClientSession(streams[0], streams[1]) as session:
                        await session.initialize()
                        result = await session.call_tool(name, arguments)
                        if result.is_error:
                            raise ValueError("MCP tool failed")
                        return result.structured_content


def arguments_for(snapshot: dict, tool: str, question: str) -> dict:
    payload = snapshot["payload"]
    scopes = {item["role"]: item["evidence"] for item in payload["scope_set"]}
    primary = scopes.get("primary", scopes.get("left"))
    if primary is None:
        raise ValueError("missing primary or left scope")
    scope = primary["scope"]
    args = {"snapshot_id": str(snapshot["id"])}
    if tool in {"get_batch_metrics", "get_run_provenance"} and scope.get(
        "cohort_membership_sha256"
    ):
        args["cohort_id"] = scope["cohort_membership_sha256"]
    if tool == "get_batch_metrics":
        args.update(
            batch_id=scope["batch_id"],
            inference_run_id=scope["inference_run_id"],
            metric_names=[x["metric_name"] for x in primary["metrics"]],
            class_id=scope.get("class_id"),
        )
    elif tool == "compare_batches":
        for side in ("left", "right"):
            if side not in scopes:
                raise ValueError("comparison scope missing")
            args[f"{side}_batch_id"] = scopes[side]["scope"]["batch_id"]
            args[f"{side}_inference_run_id"] = scopes[side]["scope"]["inference_run_id"]
        args["metric_names"] = [x["metric_name"] for x in primary["metrics"]]
    elif tool == "get_quality_report":
        args.update(
            dataset_version_id=scope["dataset_version_id"], batch_id=scope["batch_id"]
        )
    elif tool == "get_run_provenance":
        args["inference_run_id"] = scope["inference_run_id"]
    elif tool == "search_documents":
        pin = payload.get("pinned_retrieval")
        if not pin:
            raise ValueError("retrieval index is not pinned")
        args.update(
            query=question,
            corpus_version_id=pin["corpus_version_id"],
            retrieval_index_id=pin["retrieval_index_id"],
            top_k=4,
        )
    else:
        raise ValueError("unsupported tool")
    return args


async def collect(
    snapshot: dict, plan: Plan, question: str, client, evidence_kind: str
) -> Bundle:
    names = [call.tool for call in plan.calls]
    if len(names) != len(set(names)):
        raise ValueError("duplicate tool selection")
    # Validate all arguments before the first call.
    requests = [(name, arguments_for(snapshot, name, question)) for name in names]
    facts, passages, trace = [], [], []
    for name, args in requests:
        async with asyncio.timeout(30):
            result = (
                SCHEMAS[name]
                .model_validate(await client.call(name, args))
                .model_dump(mode="json")
            )
        if (
            result["snapshot_id"] != str(snapshot["id"])
            or result["snapshot_sha256"] != snapshot["payload_sha256"]
        ):
            raise ValueError("MCP snapshot identity mismatch")
        trace.append(
            {"tool": name, "arguments": args, "result_sha256": content_sha256(result)}
        )
        if name == "get_batch_metrics":
            if (
                result["scope"]["batch_id"] != args["batch_id"]
                or result["scope"]["inference_run_id"] != args["inference_run_id"]
                or result["scope"].get("cohort_membership_sha256")
                != args.get("cohort_id")
            ):
                raise ValueError("metric scope mismatch")
            for metric in result["metrics"]:
                if (
                    metric["value"] is not None
                    and metric["evidence_status"] == "available"
                ):
                    facts.append(
                        Fact(
                            reference=f"n{len(facts)}",
                            metric_name=metric["metric_name"],
                            value=metric["value"],
                            unit=metric["unit"],
                            # This operational route has one immutable primary scope.
                            # Its full IDs and filters are bound by the saved snapshot
                            # and tool trace. Keep the denominator visible to the model.
                            basis={
                                "scope": "primary",
                                "denominator_name": metric["denominator_name"],
                                "denominator_value": metric["denominator_value"],
                            }
                            if evidence_kind == "azure-research"
                            else {
                                "scope": result["scope"],
                                "coverage": result["coverage"],
                                "definition_sha256": metric["definition_sha256"],
                                "denominator_name": metric["denominator_name"],
                                "denominator_value": metric["denominator_value"],
                                "filters": metric["filters"],
                            },
                        )
                    )
        elif name == "compare_batches":
            for metric in result["metrics"]:
                if metric["absolute_delta"] is not None:
                    facts.append(
                        Fact(
                            reference=f"n{len(facts)}",
                            metric_name=metric["metric_name"] + ".absolute_delta",
                            value=metric["absolute_delta"],
                            unit=metric["unit"],
                            basis={
                                "left": metric["left"],
                                "right": metric["right"],
                                "definition_sha256": metric["definition_sha256"],
                            },
                        )
                    )
            if snapshot["payload"].get("projection_version") == "m5t2-v1":
                for metric in result["metrics"]:
                    for field, unit in (
                        ("relative_delta", "fraction"),
                        ("percentage_point_delta", "percentage_points"),
                    ):
                        if metric[field] is not None:
                            facts.append(
                                Fact(
                                    reference=f"n{len(facts)}",
                                    metric_name=metric["metric_name"] + "." + field,
                                    value=metric[field],
                                    unit=unit,
                                    basis={
                                        "left": metric["left"],
                                        "right": metric["right"],
                                        "definition_sha256": metric[
                                            "definition_sha256"
                                        ],
                                    },
                                )
                            )
        elif name == "get_quality_report":
            for key in ("finding_count", "quarantined_image_count"):
                facts.append(
                    Fact(
                        reference=f"n{len(facts)}",
                        metric_name=key,
                        value=result[key],
                        unit="findings" if key == "finding_count" else "images",
                        basis={
                            "dataset_version_id": result["dataset_version_id"],
                            "batch_id": result["batch_id"],
                            "coverage": result["coverage"],
                        },
                    )
                )
        elif name == "search_documents":
            if (result["corpus_version_id"], result["index_id"], result["query"]) != (
                args["corpus_version_id"],
                args["retrieval_index_id"],
                question,
            ):
                raise ValueError("retrieval scope mismatch")
            for hit in result["results"]:
                if (
                    hashlib.sha256(hit["text"].encode()).hexdigest()
                    != hit["chunk_sha256"]
                ):
                    raise ValueError("citation text hash mismatch")
                passages.append(
                    Passage(reference=hit["chunk_id"], text=hit["text"], citation=hit)
                )
    bundle = Bundle(
        snapshot_id=str(snapshot["id"]),
        snapshot_sha256=snapshot["payload_sha256"],
        evidence_kind=evidence_kind,
        facts=facts,
        passages=passages,
        trace=trace,
    )
    if len(json.dumps(bundle.projection()).encode()) > 20000:
        raise ValueError("evidence projection exceeds limit")
    return bundle
