"""Explicit local inspection; never writes research runs or predictions."""

import json
import logging
import os
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import Response
from sqlalchemy import text

from api.analytics import require_evidence
from api.dashboard import _plain, artifact_root, upload_path
from worker.catalog_store import check_blob, store_blob
from worker.detection_overlay import RENDERER_VERSION, render_overlay
from worker.inference import UltralyticsPredictor, validate_predictions
from worker.inventory import canonical_json
from worker.validation import CLASSES, sha256

router = APIRouter(prefix="/app/inspections", dependencies=[Depends(require_evidence)])


@router.get("/capability")
def capability():
    enabled = os.environ.get("VISIONQ_LOCAL_INSPECTION") == "1"
    return {
        "available": enabled,
        "default_model_id": os.environ.get("VISIONQ_INSPECTION_MODEL_ID")
        if enabled
        else None,
        "uploads_available": os.environ.get("VISIONQ_DISABLE_UPLOADS") != "1",
        "reason": None
        if enabled
        else "Local detector execution is unavailable on this host.",
    }


@router.get("/{upload_id}")
def history(upload_id: UUID, request: Request):
    with request.app.state.engine.connect() as connection:
        rows = (
            connection.execute(
                text(
                    "SELECT * FROM upload_inspections WHERE upload_id=:id ORDER BY created_at DESC"
                ),
                {"id": upload_id},
            )
            .mappings()
            .all()
        )
    return {"items": [_plain(dict(row)) for row in rows]}


@router.post("/{upload_id}/{model_id}")
def execute(upload_id: UUID, model_id: UUID, request: Request):
    if not capability()["available"]:
        raise HTTPException(503, capability()["reason"])
    root = artifact_root(request)
    with request.app.state.engine.connect() as connection:
        # Session lock survives state commits and releases on connection loss.
        locked = connection.scalar(text("SELECT pg_try_advisory_lock(714061001)"))
        connection.commit()
        if not locked:
            raise HTTPException(409, "Another local inspection is running")
        try:
            with connection.begin():
                upload = (
                    connection.execute(
                        text("SELECT * FROM image_upload_requests WHERE id=:id"),
                        {"id": upload_id},
                    )
                    .mappings()
                    .one_or_none()
                )
                model = (
                    connection.execute(
                        text("SELECT * FROM models WHERE id=:id"), {"id": model_id}
                    )
                    .mappings()
                    .one_or_none()
                )
                if upload is None or model is None:
                    raise HTTPException(404, "Unknown upload or model")
                if model["architecture"] != "yolo11n" or model["classes"] != list(
                    CLASSES
                ):
                    raise HTTPException(422, "Unsupported inspection model")
                provenance = _plain(dict(model))
                provenance.update(
                    device="cpu",
                    renderer_version=RENDERER_VERSION,
                    image_sha256=upload["content_sha256"],
                )
                connection.execute(
                    text(
                        "INSERT INTO upload_inspections (id,upload_id,model_id,provenance) VALUES (:id,:upload,:model,CAST(:provenance AS jsonb)) ON CONFLICT (upload_id,model_id) DO NOTHING"
                    ),
                    dict(
                        id=uuid4(),
                        upload=upload_id,
                        model=model_id,
                        provenance=json.dumps(provenance),
                    ),
                )
                row = (
                    connection.execute(
                        text(
                            "SELECT * FROM upload_inspections WHERE upload_id=:upload AND model_id=:model"
                        ),
                        dict(upload=upload_id, model=model_id),
                    )
                    .mappings()
                    .one()
                )
                if row["status"] == "succeeded":
                    return _plain(dict(row))
                if row["provenance"] != provenance:
                    raise HTTPException(409, "Inspection provenance changed")
                connection.execute(
                    text(
                        "UPDATE upload_inspections SET status='running', attempts=attempts+1,last_error=NULL,finished_at=NULL WHERE id=:id"
                    ),
                    {"id": row["id"]},
                )
            try:
                image = upload_path(root, upload["content_sha256"])
                content = image.read_bytes()
                if (
                    len(content) != upload["byte_count"]
                    or sha256(content) != upload["content_sha256"]
                ):
                    raise ValueError("Upload checksum mismatch")
                check_blob(root, model["checkpoint_sha256"], model["checkpoint_bytes"])
                config = model["inference_config"]
                predictor = UltralyticsPredictor(
                    root / "catalog/objects" / model["checkpoint_sha256"],
                    config.get("preprocessing", "rgb"),
                )
                raw = predictor(image, config["settings"], "cpu")
                result = validate_predictions(
                    raw,
                    upload["width"],
                    upload["height"],
                    len(CLASSES),
                    config["confidence_threshold"],
                )
                boxes = [
                    dict(
                        class_id=d["cls"],
                        confidence=d["conf"],
                        **dict(
                            zip(
                                ("box_xmin", "box_ymin", "box_xmax", "box_ymax"),
                                d["box"],
                            )
                        ),
                    )
                    for d in result["detections"]
                ]
                overlay = render_overlay(content, boxes)
                digest = sha256(overlay)
                store_blob(root, digest, overlay)
                result.update(overlay_sha256=digest, overlay_bytes=len(overlay))
                with connection.begin():
                    connection.execute(
                        text(
                            "UPDATE upload_inspections SET status='succeeded',result=CAST(:result AS jsonb),finished_at=now() WHERE id=:id"
                        ),
                        dict(id=row["id"], result=canonical_json(result).decode()),
                    )
            except Exception:
                logging.getLogger(__name__).exception("Local inspection failed")
                connection.rollback()
                with connection.begin():
                    connection.execute(
                        text(
                            "UPDATE upload_inspections SET status='failed',last_error='Local detector execution failed; inspect server logs and retry',finished_at=now() WHERE id=:id"
                        ),
                        {"id": row["id"]},
                    )
                raise HTTPException(
                    503,
                    "Local inspection failed; retry after checking the detector configuration",
                ) from None
            return history(upload_id, request)
        finally:
            connection.rollback()
            connection.execute(text("SELECT pg_advisory_unlock(714061001)"))
            connection.commit()


@router.get("/{upload_id}/overlay/{inspection_id}")
def overlay(upload_id: UUID, inspection_id: UUID, request: Request):
    root = artifact_root(request)
    with request.app.state.engine.connect() as connection:
        result = connection.scalar(
            text(
                "SELECT result FROM upload_inspections WHERE id=:id AND upload_id=:upload AND status='succeeded'"
            ),
            dict(id=inspection_id, upload=upload_id),
        )
    if result is None:
        raise HTTPException(404, "No successful inspection overlay")
    try:
        check_blob(root, result["overlay_sha256"], result["overlay_bytes"])
        content = (root / "catalog/objects" / result["overlay_sha256"]).read_bytes()
    except (OSError, ValueError):
        raise HTTPException(503, "Inspection overlay is missing or corrupt") from None
    return Response(content, media_type="image/png")
