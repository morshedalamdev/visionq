"""API-owned analytics snapshot routes."""

from __future__ import annotations

import hmac
import os

from fastapi import APIRouter, Depends, HTTPException, Request, Security, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.engine import Engine

from analytics.metrics import (
    AnalyticsScope,
    MetricDefinitionError,
    metric_catalogue,
    normalize_metric_names,
)
from analytics.service import (
    AnalyticsCompatibilityError,
    AnalyticsScopeError,
    SnapshotContextError,
    SnapshotIntegrityError,
    SnapshotPersistenceError,
    capture_context_snapshot,
    capture_snapshot,
    compare_payloads,
    compare_scopes,
    compare_snapshots,
    read_snapshot,
)
from api.schemas import (
    AnalyticsScopeRequest,
    ContextSnapshotCreateRequest,
    ScopeComparisonRequest,
    SnapshotComparisonRequest,
    SnapshotCreateRequest,
)

router = APIRouter(prefix="/analytics", tags=["analytics"])
bearer = HTTPBearer(auto_error=False)


def require_token(
    request: Request,
    credentials: HTTPAuthorizationCredentials | None = Security(bearer),
) -> None:
    expected = request.app.state.analytics_api_token or os.environ.get(
        "VISIONQ_ANALYTICS_API_TOKEN"
    )
    if expected is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="analytics API authorization is not configured",
        )
    supplied = credentials.credentials if credentials else ""
    if not expected or not hmac.compare_digest(supplied, expected):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="invalid analytics API credentials",
            headers={"WWW-Authenticate": "Bearer"},
        )


def require_evidence(
    request: Request,
    credentials: HTTPAuthorizationCredentials | None = Security(bearer),
) -> None:
    expected = request.app.state.evidence_api_token or os.environ.get(
        "VISIONQ_EVIDENCE_API_TOKEN"
    )
    operator = request.app.state.analytics_api_token or os.environ.get(
        "VISIONQ_ANALYTICS_API_TOKEN"
    )
    if not expected or expected == operator:
        raise HTTPException(503, "engineering access unavailable")
    if not credentials or not hmac.compare_digest(credentials.credentials, expected):
        raise HTTPException(
            401,
            "engineering authorization required",
            headers={"WWW-Authenticate": "Bearer"},
        )


def engine_for(request: Request) -> Engine:
    return request.app.state.engine


def as_scope(request: AnalyticsScopeRequest) -> AnalyticsScope:
    return AnalyticsScope.from_values(
        str(request.dataset_version_id),
        str(request.batch_id),
        str(request.inference_run_id),
        request.class_id,
    )


def analytics_http_error(exc: Exception) -> HTTPException:
    if isinstance(exc, AnalyticsCompatibilityError):
        return HTTPException(status_code=409, detail=str(exc))
    if isinstance(exc, AnalyticsScopeError):
        return HTTPException(status_code=404, detail=str(exc))
    if isinstance(exc, SnapshotPersistenceError):
        return HTTPException(status_code=503, detail=str(exc))
    if isinstance(exc, SnapshotContextError):
        return HTTPException(status_code=409, detail=str(exc))
    if isinstance(exc, SnapshotIntegrityError):
        return HTTPException(status_code=500, detail=str(exc))
    raise exc


@router.get("/metrics", dependencies=[Depends(require_evidence)])
def metrics() -> dict:
    return metric_catalogue()


@router.post(
    "/snapshots",
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_evidence)],
)
def create_snapshot(
    body: SnapshotCreateRequest,
    engine: Engine = Depends(engine_for),
) -> dict:
    try:
        return capture_snapshot(engine, as_scope(body), body.metric_names)
    except (
        AnalyticsScopeError,
        SnapshotPersistenceError,
        SnapshotIntegrityError,
    ) as exc:
        raise analytics_http_error(exc) from exc


@router.post(
    "/context-snapshots",
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_evidence)],
)
def create_context_snapshot(
    body: ContextSnapshotCreateRequest,
    engine: Engine = Depends(engine_for),
) -> dict:
    try:
        scopes = [(scope.role, as_scope(scope)) for scope in body.scopes]
        return capture_context_snapshot(
            engine,
            scopes,
            body.metric_names,
            (
                str(body.pinned_corpus_version_id)
                if body.pinned_corpus_version_id
                else None
            ),
            (
                str(body.pinned_retrieval_index_id)
                if body.pinned_retrieval_index_id
                else None
            ),
        )
    except (
        AnalyticsScopeError,
        SnapshotContextError,
        SnapshotPersistenceError,
        SnapshotIntegrityError,
    ) as exc:
        raise analytics_http_error(exc) from exc


@router.post(
    "/context-snapshots/{snapshot_id}/compare",
    dependencies=[Depends(require_evidence)],
)
def compare_context_snapshot(
    snapshot_id: str,
    metric_names: list[str],
    engine: Engine = Depends(engine_for),
) -> dict:
    try:
        selected = list(normalize_metric_names(metric_names))
        snapshot = read_snapshot(engine, snapshot_id)
        payload = snapshot["payload"]
        if payload.get("format") != "visionq-question-snapshot-v2":
            raise AnalyticsCompatibilityError(
                "comparison requires an evidence-v2 context snapshot"
            )
        scope_set = {
            item["role"]: item["evidence"] for item in payload.get("scope_set", [])
        }
        if "left" not in scope_set or "right" not in scope_set:
            raise AnalyticsCompatibilityError(
                "snapshot does not contain left and right scopes"
            )
        return compare_payloads(
            scope_set["left"],
            scope_set["right"],
            selected,
        )
    except MetricDefinitionError as exc:
        raise HTTPException(422, str(exc)) from exc
    except (
        AnalyticsCompatibilityError,
        AnalyticsScopeError,
        SnapshotIntegrityError,
    ) as exc:
        raise analytics_http_error(exc) from exc


@router.get("/snapshots/{snapshot_id}", dependencies=[Depends(require_evidence)])
def get_snapshot(
    snapshot_id: str,
    engine: Engine = Depends(engine_for),
) -> dict:
    try:
        return read_snapshot(engine, snapshot_id)
    except (AnalyticsScopeError, SnapshotIntegrityError) as exc:
        raise analytics_http_error(exc) from exc


@router.post("/comparisons/scopes", dependencies=[Depends(require_evidence)])
def compare_analytics_scopes(
    body: ScopeComparisonRequest,
    engine: Engine = Depends(engine_for),
) -> dict:
    try:
        return compare_scopes(
            engine,
            as_scope(body.left),
            as_scope(body.right),
            body.metric_names,
        )
    except (
        AnalyticsCompatibilityError,
        AnalyticsScopeError,
        SnapshotPersistenceError,
    ) as exc:
        raise analytics_http_error(exc) from exc


@router.post("/comparisons/snapshots", dependencies=[Depends(require_evidence)])
def compare_analytics_snapshots(
    body: SnapshotComparisonRequest,
    engine: Engine = Depends(engine_for),
) -> dict:
    try:
        return compare_snapshots(
            engine,
            str(body.left_snapshot_id),
            str(body.right_snapshot_id),
            body.metric_names,
        )
    except (
        AnalyticsCompatibilityError,
        AnalyticsScopeError,
        SnapshotIntegrityError,
    ) as exc:
        raise analytics_http_error(exc) from exc
