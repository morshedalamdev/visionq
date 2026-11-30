from __future__ import annotations

import io

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from PIL import Image

from api import dashboard
from api.main import create_app


def test_upload_checks_pixel_limit_before_decoding(monkeypatch, tmp_path):
    stream = io.BytesIO()
    Image.new("RGB", (3, 3)).save(stream, "PNG")
    monkeypatch.setattr(dashboard, "PIXEL_LIMIT", 8)
    monkeypatch.setattr(
        "PIL.PngImagePlugin.PngImageFile.load",
        lambda self: pytest.fail("decoded before limit check"),
    )
    app = create_app(
        engine=object(), analytics_api_token="secret", artifact_root=tmp_path
    )
    with TestClient(app) as client:
        response = client.post(
            "/app/uploads",
            headers={"Authorization": "Bearer secret"},
            files={"file": ("image.png", stream.getvalue(), "image/png")},
        )
    assert response.status_code == 422
    assert "megapixel" in response.json()["detail"]


def test_upload_storage_rejects_symlinked_parent(tmp_path):
    root = tmp_path / "storage"
    root.mkdir()
    external = tmp_path / "external"
    external.mkdir()
    (root / "uploads").symlink_to(external, target_is_directory=True)
    with pytest.raises(HTTPException, match="symlink"):
        dashboard.upload_path(root, "a" * 64)
    assert list(external.iterdir()) == []


@pytest.mark.parametrize("declare_length", [False, True])
def test_upload_limits_multipart_before_form_parsing(
    tmp_path, monkeypatch, declare_length
):
    from api import main

    monkeypatch.setattr(main, "UPLOAD_BODY_LIMIT", 64)
    app = create_app(
        engine=object(), analytics_api_token="secret", artifact_root=tmp_path
    )
    headers = {"Content-Type": "multipart/form-data; boundary=test"}
    content = (
        b'--test\r\nContent-Disposition: form-data; name="file"; filename="x"\r\n\r\n'
        + b"a" * 128
    )
    if declare_length:
        headers["Content-Length"] = str(len(content))
    with TestClient(app) as client:
        response = client.post(
            "/app/uploads", content=iter([content[:75], content[75:]]), headers=headers
        )
    assert response.status_code == 413
    assert list(tmp_path.iterdir()) == []


def test_upload_rejects_batch_without_dataset(tmp_path):
    stream = io.BytesIO()
    Image.new("RGB", (3, 3)).save(stream, "PNG")
    app = create_app(
        engine=object(), analytics_api_token="secret", artifact_root=tmp_path
    )
    with TestClient(app) as client:
        response = client.post(
            "/app/uploads",
            headers={"Authorization": "Bearer secret"},
            files={"file": ("image.png", stream.getvalue(), "image/png")},
            data={"batch_id": "00000000-0000-0000-0000-000000000001"},
        )
    assert response.status_code == 422
    assert "requires a dataset" in response.json()["detail"]


def test_disabled_upload_capability_and_backend_guard(monkeypatch, tmp_path):
    monkeypatch.setenv("VISIONQ_DISABLE_UPLOADS", "1")
    monkeypatch.setenv("VISIONQ_LOCAL_INSPECTION", "0")
    app = create_app(
        engine=object(), analytics_api_token="secret", artifact_root=tmp_path
    )
    with TestClient(app) as client:
        headers = {"Authorization": "Bearer secret"}
        capability = client.get("/app/inspections/capability", headers=headers)
        assert capability.json()["uploads_available"] is False
        assert capability.json()["available"] is False
        assert client.get("/app/inspections/capability").status_code == 401
        response = client.post(
            "/app/uploads",
            headers=headers,
            files={"file": ("x.png", b"not-decoded", "image/png")},
        )
        assert response.status_code == 503
        assert list(tmp_path.iterdir()) == []
