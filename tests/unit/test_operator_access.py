import pytest
from fastapi.testclient import TestClient

from api.main import create_app


@pytest.mark.parametrize("key", [None, "shared"])
def test_evidence_unavailable_without_separate_key(monkeypatch, key):
    monkeypatch.delenv("VISIONQ_EVIDENCE_API_TOKEN", raising=False)
    app = create_app(
        engine=object(), analytics_api_token="shared", evidence_api_token=key
    )
    with TestClient(app) as client:
        header = {"Authorization": "Bearer shared"}
        assert (
            client.get(
                "/operator/app/inspections/capability", headers=header
            ).status_code
            == 200
        )
        assert client.get("/app/agent-fixture", headers=header).status_code == 503
        assert (
            client.post("/retrieval/search", headers=header, json={}).status_code == 503
        )


def test_operator_error_hides_evidence(monkeypatch):
    from analytics.service import SnapshotPersistenceError
    from api import analytics

    def fail(*args):
        raise SnapshotPersistenceError("internal-only")

    monkeypatch.setattr(analytics, "capture_context_snapshot", fail)
    uid = "11111111-1111-1111-1111-111111111111"
    scope = {
        "role": "primary",
        "dataset_version_id": uid,
        "batch_id": uid,
        "inference_run_id": uid,
    }
    with TestClient(
        create_app(engine=object(), analytics_api_token="operator")
    ) as client:
        response = client.post(
            "/operator/analytics/context-snapshots",
            json={"scopes": [scope]},
            headers={"Authorization": "Bearer operator"},
        )
        assert response.status_code == 503
        assert "internal-only" not in response.text


def test_deployed_mounts_and_public_assets(monkeypatch, tmp_path):
    import importlib
    import sys

    names = (
        "index.html",
        "visionq.png",
        "surface-study.webp",
        "inter.woff2",
        "icons/lucide.svg",
        "assets/application.js",
    )
    for name in names:
        path = tmp_path / name
        path.parent.mkdir(exist_ok=True)
        path.write_text(name)
    monkeypatch.setenv("VISIONQ_WEB_ROOT", str(tmp_path))
    monkeypatch.setenv("VISIONQ_ANALYTICS_API_TOKEN", "operator")
    monkeypatch.setenv("VISIONQ_EVIDENCE_API_TOKEN", "engineer")
    # The deployment module binds the build directory at process start.
    monkeypatch.delitem(sys.modules, "api.defense", raising=False)
    deployment = importlib.import_module("api.defense")
    client = TestClient(deployment.app)
    try:
        assert client.get("/").text == "index.html"
        for name in names[1:]:
            assert client.get("/" + name).text == name
        for prefix in ("", "/api"):
            path = prefix + "/operator/app/inspections/capability"
            assert (
                client.get(
                    path, headers={"Authorization": "Bearer incorrect"}
                ).status_code
                == 401
            )
            assert (
                client.get(
                    path, headers={"Authorization": "Bearer operator"}
                ).status_code
                == 200
            )
            assert (
                client.get(
                    prefix + "/app/agent-fixture",
                    headers={"Authorization": "Bearer operator"},
                ).status_code
                == 401
            )
        from api import main

        monkeypatch.setattr(main, "UPLOAD_BODY_LIMIT", 8)
        response = client.post(
            "/api/operator/app/uploads",
            files={"file": ("test.png", b"large enough", "image/png")},
            headers={"Authorization": "Bearer operator"},
        )
        assert response.status_code == 413
    finally:
        client.close()
        sys.modules.pop("api.defense", None)
