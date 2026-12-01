"""Exercise operator access and projections on persisted evidence and fresh writes."""

from uuid import uuid4

from fastapi.testclient import TestClient
from mcp_support import build_inference_scope, prediction, run_scope
from test_dashboard_api import png_bytes

from agent.store import AgentStore
from api import inspection, operator
from api.main import create_app

OPERATOR = {"Authorization": "Bearer operator-test"}
ENGINEER = {"Authorization": "Bearer evidence-test"}


def test_operator_inspection_and_snapshot(postgres_engine, tmp_path, monkeypatch):
    fixture = build_inference_scope(postgres_engine, tmp_path, "operator-release")
    run_id = run_scope(fixture, "cpu", prediction)
    app = create_app(
        engine=postgres_engine,
        analytics_api_token="operator-test",
        evidence_api_token="evidence-test",
        artifact_root=fixture["root"],
    )
    monkeypatch.setenv("VISIONQ_LOCAL_INSPECTION", "1")
    monkeypatch.setattr(
        inspection,
        "UltralyticsPredictor",
        lambda *args: lambda *a: [{"cls": 0, "conf": 1.0, "box": [0, 0, 3, 3]}],
    )
    with TestClient(app) as client:

        def get(path):
            return client.get("/operator" + path, headers=OPERATOR)

        def post(path, **kwargs):
            return client.post("/operator" + path, headers=OPERATOR, **kwargs)

        assert client.get("/operator/app/datasets").status_code == 401
        assert get("/app/datasets").status_code == 200
        run = get(f"/app/runs/{run_id}").json()
        assert run["id"] == str(run_id)
        assert {"model_sha256", "config", "inference_config"}.isdisjoint(run)
        created = post(
            "/app/uploads", files={"file": ("operator.png", png_bytes(), "image/png")}
        )
        assert created.status_code == 201
        upload = created.json()
        assert get(upload["artifact_url"]).content == png_bytes()
        assert "content_sha256" not in upload
        model = fixture["model"]["id"]
        endpoint = f"/app/inspections/{upload['id']}"
        first = post(f"{endpoint}/{model}").json()["items"][0]
        assert (
            first
            == post(f"{endpoint}/{model}").json()
            == get(endpoint).json()["items"][0]
        )
        assert set(first) == {"id", "model_id", "upload_id", "status", "result"}
        assert set(first["result"]) == {"detection_count", "detections"}
        assert first["result"]["detections"] == [
            {"cls": 0, "conf": 1, "box": [0, 0, 3, 3]}
        ]
        assert get(f"{endpoint}/overlay/{first['id']}").status_code == 200
        scope = {
            "role": "primary",
            "batch_id": str(fixture["batch"]["batch_id"]),
            "inference_run_id": str(run_id),
            "dataset_version_id": str(fixture["batch"]["dataset_version_id"]),
        }
        snapshot = post(
            "/analytics/context-snapshots",
            json={"scopes": [scope], "metric_names": ["predicted_box_count"]},
        )
        assert snapshot.status_code == 201, snapshot.text
        evidence = snapshot.json()["payload"]["scope_set"][0]["evidence"]
        assert set(evidence) == {"metrics", "evaluation_links"}
        assert evidence["metrics"][0]["metric_name"] == "predicted_box_count"
        assert "sha256" not in snapshot.text
        for path in (
            f"/analytics/snapshots/{snapshot.json()['id']}",
            endpoint,
            "/app/agent-fixture",
            f"/app/runs/{run_id}",
        ):
            assert client.get(path, headers=OPERATOR).status_code == 401
            assert client.get(path, headers=ENGINEER).status_code == 200


def test_answer_read_create_and_history_boundary(postgres_engine, monkeypatch):
    store = AgentStore(postgres_engine)
    qid = "neu-performance-device"

    def save(kind):
        ref = store.begin(
            {
                "question_id": qid,
                "question": operator.QUESTIONS[qid],
                "bundle": {"evidence_kind": kind, "trace": ["internal-only"]},
            }
        )
        store.append(ref, "original", {"raw_content": "internal-only"})
        store.append(
            ref,
            "final",
            {
                "status": "answered",
                "original_checks": {"raw": "internal-only"},
                "document_claims": [
                    {
                        "excerpt": operator.PERFORMANCE_SENTENCE,
                        "citation": {
                            "title": "NEU-DET detector performance",
                            "text": "internal-only",
                        },
                    },
                    {"excerpt": "internal-only", "citation": {"title": "private"}},
                ],
            },
        )
        return ref

    released = save("azure-research")
    private = save("development-fixture")
    calls = []

    async def generate(body, request):
        calls.append(body.question_id)
        return store.read(released)

    monkeypatch.setattr(operator.agent, "answer", generate)
    monkeypatch.setattr(
        operator.agent,
        "questions",
        lambda: {
            "questions": [
                {
                    "id": qid,
                    "question": operator.QUESTIONS[qid],
                    "evidence_kind": "azure-research",
                },
                {
                    "id": "dev",
                    "question": "internal-only",
                    "evidence_kind": "development-fixture",
                },
            ]
        },
    )
    app = create_app(
        engine=postgres_engine,
        analytics_api_token="operator-test",
        evidence_api_token="evidence-test",
    )
    with TestClient(app) as client:
        root = "/operator/agent"
        assert client.get(root + "/questions", headers=OPERATOR).json()[
            "questions"
        ] == [{"id": qid, "question": operator.QUESTIONS[qid]}]
        assert (
            client.post(
                root + "/answers", headers=OPERATOR, json={"question_id": "dev"}
            ).status_code
            == 422
        )
        answer = client.post(
            root + "/answers", headers=OPERATOR, json={"question_id": qid}
        )
        assert answer.status_code == 200
        assert "internal-only" not in answer.text and "original" not in answer.text
        assert answer.json()["stages"]["final"]["document_claims"] == [
            {
                "excerpt": operator.PERFORMANCE_SENTENCE,
                "citation": {"title": "NEU-DET detector performance"},
            }
        ]
        assert (
            client.get(root + "/answers/" + released, headers=OPERATOR).json()
            == answer.json()
        )
        assert calls == [qid]
        history = client.get(root + "/answers", headers=OPERATOR).json()["items"]
        assert released in {r["id"] for r in history}
        assert private not in {r["id"] for r in history}
        for ref in (private, str(uuid4())):
            assert (
                client.get(root + "/answers/" + ref, headers=OPERATOR).status_code
                == 404
            )
        assert (
            client.get("/agent/answers/" + released, headers=OPERATOR).status_code
            == 401
        )
        assert (
            "internal-only"
            in client.get("/agent/answers/" + released, headers=ENGINEER).text
        )
