"""Authenticated UI routes. Full evidence uses the separate engineering credential."""

from typing import Generic, Literal, TypeVar
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.routing import APIRoute
from pydantic import BaseModel
from sqlalchemy import text

from api import agent, analytics, dashboard, inspection
from api.analytics import require_token
from api.dashboard_schemas import Detection, Page


class OperatorRoute(APIRoute):
    """Keep internal error messages and validation inputs out of operator responses."""

    def get_route_handler(self):
        handle = super().get_route_handler()

        async def operator_handler(request):
            try:
                return await handle(request)
            except RequestValidationError:
                raise HTTPException(422, "Invalid request parameters") from None
            except HTTPException as exc:
                messages = {
                    401: "Operator access required",
                    404: "Requested record is unavailable",
                    409: "Request conflicts with the current state",
                    413: "Upload exceeds the size limit",
                    422: "The request could not be accepted",
                    503: "This operation is temporarily unavailable",
                }
                raise HTTPException(
                    exc.status_code,
                    messages.get(exc.status_code, "Request failed"),
                    headers=exc.headers,
                ) from None

        return operator_handler


router = APIRouter(
    prefix="/operator", dependencies=[Depends(require_token)], route_class=OperatorRoute
)
T = TypeVar("T")


class Items(BaseModel, Generic[T]):
    items: list[T]


class Paged(Items[T]):
    page: Page


class Dataset(BaseModel):
    id: str
    dataset_name: str
    version: int
    evidence_kind: str
    created_at: str
    asset_count: int
    batch_count: int
    latest_ingestion_status: str | None
    error_quality_issue_count: int
    warning_quality_issue_count: int


class Quality(BaseModel):
    rule_id: str
    severity: str
    count: int
    asset_count: int


class DatasetSummary(BaseModel):
    dataset: Dataset
    splits: dict[str, int]
    quality_by_rule: list[Quality]


class Batch(BaseModel):
    id: str
    kind: str
    split: str | None
    member_count: int


class Run(BaseModel):
    id: str
    batch_id: str
    model_id: str
    status: str
    evidence_kind: str
    architecture: str
    expected_items: int
    succeeded_items: int
    failed_items: int
    pending_items: int
    running_items: int
    started_at: str | None
    finished_at: str | None
    created_at: str


class RunDetail(Run):
    dataset_name: str
    dataset_release: int
    batch_split: str | None
    batch_kind: str


class ImageResult(BaseModel):
    asset_id: str
    status: str
    width: int
    height: int
    detection_count: int | None
    image_url: str
    overlay_url: str | None
    detections: list[Detection]


class Upload(BaseModel):
    id: str
    original_filename: str
    byte_count: int
    media_type: str
    width: int
    height: int
    artifact_url: str
    status: str
    created_at: str


class Box(BaseModel):
    cls: int
    conf: float
    box: tuple[float, float, float, float]


class Findings(BaseModel):
    detection_count: int
    detections: list[Box]


class Inspection(BaseModel):
    id: str
    upload_id: str
    model_id: str
    status: str
    result: Findings | None


class Capability(BaseModel):
    available: bool
    uploads_available: bool
    default_model_id: str | None
    reason: str | None


# Reuse the database queries and operational writes. FastAPI validates and
# serializes their return values through the narrower models on these routes.
router.get("/app/datasets", response_model=Paged[Dataset])(dashboard.list_datasets)
router.get("/app/datasets/{dataset_id}", response_model=DatasetSummary)(
    dashboard.dataset_summary
)
router.get("/app/batches", response_model=Paged[Batch])(dashboard.list_batches)
router.get("/app/runs", response_model=Paged[Run])(dashboard.list_runs)
router.get("/app/runs/{run_id}", response_model=RunDetail)(dashboard.run_detail)
router.get("/app/runs/{run_id}/images", response_model=Paged[ImageResult])(
    dashboard.run_images
)
router.get("/app/artifacts/{checksum}")(dashboard.artifact)
router.post("/app/uploads", response_model=Upload, status_code=201)(
    dashboard.upload_image
)
router.get("/app/uploads", response_model=Paged[Upload])(dashboard.list_uploads)
router.get("/app/uploads/{upload_id}", response_model=Upload)(dashboard.get_upload)
router.get("/app/uploads/{upload_id}/image")(dashboard.upload_image_bytes)
router.get("/app/inspections/capability", response_model=Capability)(
    inspection.capability
)
router.get("/app/inspections/{upload_id}", response_model=Items[Inspection])(
    inspection.history
)
router.post(
    "/app/inspections/{upload_id}/{model_id}",
    response_model=Items[Inspection] | Inspection,
)(inspection.execute)
router.get("/app/inspections/{upload_id}/overlay/{inspection_id}")(inspection.overlay)


class Metric(BaseModel):
    metric_name: str
    value: float | None
    unit: str
    denominator_name: str | None
    denominator_value: float | None
    reason: str | None


class Score(BaseModel):
    precision: float | None = None
    recall: float | None = None
    f1: float | None = None


class ClassScore(Score):
    class_id: int
    support: int


class OperatingResult(BaseModel):
    micro: Score
    macro_f1: float | None
    per_class: list[ClassScore]


class Operating(BaseModel):
    result: OperatingResult


class ClassAP(BaseModel):
    class_id: int
    ap50: float | None
    ap50_95: float | None


class AveragePrecision(BaseModel):
    map50: float | None
    map50_95: float | None
    per_class: list[ClassAP]


class Coverage(BaseModel):
    evaluated_images: int


class Timing(BaseModel):
    median_ms: float
    p95_ms: float


class Stages(BaseModel):
    full_pipeline: Timing


class Measurements(BaseModel):
    throughput_images_per_second: float
    stages: Stages


class Results(BaseModel):
    ap_evaluation: AveragePrecision | None = None
    operating_evaluation: Operating | None = None
    coverage: Coverage | None = None
    measurements: Measurements | None = None


class Evaluation(BaseModel):
    kind: Literal["evaluation", "performance"]
    evidence_class: str
    results: Results


class EvaluationLinks(Items[Evaluation]):
    available: bool


class Summary(BaseModel):
    metrics: list[Metric]
    evaluation_links: EvaluationLinks | None = None


class Scope(BaseModel):
    role: str
    evidence: Summary


class ScopeSet(BaseModel):
    scope_set: list[Scope]


class Snapshot(BaseModel):
    id: str
    payload: ScopeSet


class Value(BaseModel):
    value: float | None


class Comparison(BaseModel):
    metric_name: str
    unit: str
    left: Value
    right: Value
    absolute_delta: float | None
    relative_delta: float | None
    percentage_point_delta: float | None


class Comparisons(BaseModel):
    metrics: list[Comparison]


router.post("/analytics/context-snapshots", response_model=Snapshot, status_code=201)(
    analytics.create_context_snapshot
)
router.post(
    "/analytics/context-snapshots/{snapshot_id}/compare", response_model=Comparisons
)(analytics.compare_context_snapshot)


# The released registry also contains engineering questions. Match both the
# fixed product question and its authorization class before accessing a model.
QUESTIONS = {
    "neu-test-box-count": "How many predicted boxes were recorded for the released NEU-DET test batch?",
    "neu-performance-device": "According to the detector performance documentation, which device was used to measure latency?",
}
PERFORMANCE_SENTENCE = (
    "Detector latency was measured on the Apple MPS device with a batch size of one."
)


def visible(question_id, question, kind):
    return (
        question_id in QUESTIONS
        and QUESTIONS[question_id] == question
        and kind == "azure-research"
    )


@router.get("/agent/questions")
def questions():
    return {
        "questions": [
            {"id": q["id"], "question": q["question"]}
            for q in agent.questions()["questions"]
            if visible(q["id"], q["question"], q["evidence_kind"])
        ]
    }


def display_answer(record):
    evidence = record["evidence"]
    qid = evidence.get("question_id")
    if not visible(
        qid, evidence.get("question"), evidence.get("bundle", {}).get("evidence_kind")
    ):
        raise HTTPException(404, "answer not found")
    final = record["stages"].get("final", {})
    numeric = []
    documents = []
    for claim in final.get("numeric_claims", []):
        if (
            qid == "neu-test-box-count"
            and claim.get("metric_name") == "predicted_box_count"
            and claim.get("unit") == "boxes"
            and type(claim.get("value")) in (int, float)
        ):
            basis = claim.get("basis", {})
            denominator = basis.get("denominator_value")
            public_basis = (
                {
                    "denominator_name": "processed_image_count",
                    "denominator_value": denominator,
                }
                if basis.get("denominator_name") == "processed_image_count"
                and type(denominator) is int
                else {}
            )
            numeric.append(
                {
                    "metric_name": "predicted_box_count",
                    "unit": "boxes",
                    "basis": public_basis,
                    "value": claim["value"],
                }
            )
    for claim in final.get("document_claims", []):
        excerpt = claim.get("excerpt")
        if (
            qid == "neu-performance-device"
            and isinstance(excerpt, str)
            and excerpt.strip()
            and excerpt in PERFORMANCE_SENTENCE
            and claim.get("citation", {}).get("title") == "NEU-DET detector performance"
        ):
            documents.append(
                {
                    "excerpt": excerpt,
                    "citation": {"title": "NEU-DET detector performance"},
                }
            )
    status = final.get("status")
    return {
        "id": record["id"],
        "evidence": {
            "question": QUESTIONS[qid],
            "bundle": {"evidence_kind": "released"},
        },
        "stages": {
            "final": {
                "status": status
                if status in ("answered", "partial", "abstained", "clarification")
                else "incomplete",
                "failure": bool(final.get("failure")),
                "numeric_claims": numeric,
                "document_claims": documents,
            }
        },
    }


@router.post("/agent/answers")
async def generate(body: agent.AgentRequest, request: Request):
    if body.question_id not in {q["id"] for q in questions()["questions"]}:
        raise HTTPException(422, "unknown operator question")
    return display_answer(await agent.answer(body, request))


@router.get("/agent/answers/{answer_id}")
def saved(answer_id: UUID, request: Request):
    return display_answer(agent.saved(answer_id, request))


@router.get("/agent/answers")
def history(request: Request):
    with request.app.state.engine.connect() as connection:
        rows = connection.execute(
            text("""
            SELECT e.id, e.created_at, e.payload->>'question_id' AS qid,
                   e.payload->>'question' AS question, f.payload->>'status' AS status
            FROM agent_evidence e LEFT JOIN agent_answer_stages f
              ON f.answer_id=e.id AND f.stage='final'
            WHERE e.payload->'bundle'->>'evidence_kind'='azure-research'
              AND e.payload->>'question_id' = ANY(:ids)
              AND e.payload->>'question' = ANY(:questions)
            ORDER BY e.created_at DESC, e.id LIMIT 50
        """),
            {"ids": list(QUESTIONS), "questions": list(QUESTIONS.values())},
        ).mappings()
        return {
            "items": [
                {
                    "id": str(row.id),
                    "created_at": row.created_at.isoformat(),
                    "question": QUESTIONS[row.qid],
                    "status": row.status
                    if row.status
                    in ("answered", "partial", "abstained", "clarification")
                    else "incomplete",
                }
                for row in rows
                if QUESTIONS[row.qid] == row.question
            ]
        }
