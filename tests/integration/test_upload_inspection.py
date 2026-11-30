"""Operational results stay outside research tables, including empty predictions."""

import pytest
from mcp_support import build_inference_scope
from sqlalchemy import text
from test_dashboard_api import dashboard_client, png_bytes

from api import inspection


@pytest.mark.parametrize("empty", [True, False])
def test_inspection_persistence_and_repeat(
    postgres_engine, tmp_path, monkeypatch, empty
):
    fixture = build_inference_scope(postgres_engine, tmp_path, f"inspection-{empty}")
    client, headers = dashboard_client(postgres_engine, fixture["root"])
    monkeypatch.setenv("VISIONQ_LOCAL_INSPECTION", "1")
    calls = []

    def predict(*args):
        calls.append(1)
        return [] if empty else [{"cls": 0, "conf": 1.0, "box": [0, 0, 3, 3]}]

    monkeypatch.setattr(inspection, "UltralyticsPredictor", lambda *args: predict)
    upload = client.post(
        "/app/uploads",
        headers=headers,
        files={"file": ("test.png", png_bytes(), "image/png")},
    ).json()
    endpoint = f"/app/inspections/{upload['id']}/{fixture['model']['id']}"
    with postgres_engine.connect() as connection:
        before = connection.scalar(text("SELECT count(*) FROM inference_runs"))
    response = client.post(endpoint, headers=headers)
    assert response.status_code == 200, response.text
    saved = client.get(f"/app/inspections/{upload['id']}", headers=headers).json()[
        "items"
    ][0]
    assert saved["status"] == "succeeded"
    assert saved["result"]["detection_count"] == (0 if empty else 1)
    assert client.post(endpoint, headers=headers).status_code == 200
    assert len(calls) == 1
    assert (
        client.get(
            f"/app/inspections/{upload['id']}/overlay/{saved['id']}", headers=headers
        ).status_code
        == 200
    )
    with postgres_engine.connect() as connection:
        assert connection.scalar(text("SELECT count(*) FROM inference_runs")) == before
    client.close()


def test_real_checkpoint_api_recovery(postgres_engine, tmp_path, monkeypatch):
    import io
    import json
    from pathlib import Path

    from PIL import Image

    from worker.catalog_store import store_blob
    from worker.validation import sha256

    checkpoint = Path("artifacts/m3t1-real-20261126/run/ultralytics/weights/best.pt")
    if not checkpoint.exists():
        pytest.skip("local trained checkpoint required")
    real = json.loads(Path("artifacts/m3t3-real/model.json").read_text())
    data = checkpoint.read_bytes()
    assert sha256(data) == real["checkpoint_sha256"]
    fixture = build_inference_scope(postgres_engine, tmp_path, "actual-inspection")
    root = fixture["root"]
    store_blob(root, real["checkpoint_sha256"], data)
    from uuid import uuid4

    from sqlalchemy import MetaData, Table

    from worker.catalog_store import values_for

    model_id = str(uuid4())
    with postgres_engine.begin() as c:
        c.execute(
            text(
                "INSERT INTO catalog_artifacts (sha256,byte_count) VALUES (:sha,:size) ON CONFLICT DO NOTHING"
            ),
            dict(sha=sha256(data), size=len(data)),
        )
        table = Table("models", MetaData(), autoload_with=c)
        record = dict(real)
        record.update(
            id=model_id,
            dataset_version_id=fixture["model"]["dataset_version_id"],
            evidence_kind="synthetic",
        )
        record.pop("created_at")
        c.execute(table.insert().values(**values_for(table, record)))
    tables = [
        "dataset_versions",
        "dataset_items",
        "batches",
        "inference_runs",
        "image_results",
        "detections",
        "analytics_snapshots",
    ]

    def counts():
        with postgres_engine.connect() as c:
            return {t: c.scalar(text(f"SELECT count(*) FROM {t}")) for t in tables}

    before = counts()
    monkeypatch.setenv("VISIONQ_LOCAL_INSPECTION", "1")
    client, headers = dashboard_client(postgres_engine, root)
    buffer = io.BytesIO()
    Image.new("RGB", (200, 200), "black").save(buffer, "PNG")
    for image in [
        buffer.getvalue(),
        Path("artifacts/m6t1-fresh/recovered-demo-overlay.png").read_bytes(),
    ]:
        uploaded = client.post(
            "/app/uploads",
            headers=headers,
            files={"file": ("local.png", image, "image/png")},
        )
        assert uploaded.status_code == 201
        upload = uploaded.json()
        endpoint = f"/app/inspections/{upload['id']}/{model_id}"
        assert client.post(endpoint).status_code == 401
        # Holding the real session lock must reject a second execution.
        with postgres_engine.connect() as lock:
            lock.execute(text("SELECT pg_advisory_lock(714061001)"))
            assert client.post(endpoint, headers=headers).status_code == 409
            lock.execute(text("SELECT pg_advisory_unlock(714061001)"))
        path = root / "uploads/objects" / upload["content_sha256"]
        path.write_bytes(b"corrupt")
        assert client.post(endpoint, headers=headers).status_code == 503
        path.write_bytes(image)
        # Simulate state left by a terminated worker; no lock remains.
        with postgres_engine.begin() as c:
            c.execute(
                text(
                    "UPDATE upload_inspections SET status='running' WHERE upload_id=CAST(:id AS uuid) AND model_id=CAST(:model AS uuid)"
                ),
                {"id": upload["id"], "model": model_id},
            )
        assert client.post(endpoint, headers=headers).status_code == 200
        history_url = f"/app/inspections/{upload['id']}"
        saved = client.get(history_url, headers=headers).json()["items"][0]
        assert saved["status"] == "succeeded" and saved["attempts"] == 2
        assert saved["provenance"]["checkpoint_sha256"] == sha256(data)
        assert saved["result"]["detection_count"] == len(saved["result"]["detections"])
        assert all(0 <= d["conf"] <= 1 for d in saved["result"]["detections"])
        assert client.post(endpoint, headers=headers).status_code == 200
        client.close()
        client, headers = dashboard_client(postgres_engine, root)
        assert client.get(history_url, headers=headers).json()["items"][0] == saved
        overlay_url = f"{history_url}/overlay/{saved['id']}"
        assert client.get(overlay_url).status_code == 401
        overlay = client.get(overlay_url, headers=headers)
        assert sha256(overlay.content) == saved["result"]["overlay_sha256"]
        assert (
            client.get("/app/artifacts/" + sha256(data), headers=headers).status_code
            == 404
        )
    assert counts() == before
    client.close()
