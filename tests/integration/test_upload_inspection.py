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
