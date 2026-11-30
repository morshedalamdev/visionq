from fastapi.testclient import TestClient

from api.main import create_app


def test_agent_routes_require_authentication(monkeypatch):
    monkeypatch.delenv("VISIONQ_AGENT_CONFIG", raising=False)
    with TestClient(
        create_app(engine=object(), analytics_api_token="secret")
    ) as client:
        assert client.get("/agent/questions").status_code == 401
        assert client.get("/agent/answers").status_code == 401
        assert (
            client.post("/agent/answers", json={"question_id": "q"}).status_code == 401
        )
        assert (
            client.get(
                "/agent/questions", headers={"Authorization": "Bearer secret"}
            ).status_code
            == 503
        )
