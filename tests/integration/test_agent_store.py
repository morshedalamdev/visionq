import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from agent.store import AgentStore


def test_agent_evidence_commits_and_survives_new_store(postgres_engine):
    store = AgentStore(postgres_engine)
    answer_id = store.begin({"question": "synthetic", "bundle": {}})
    assert AgentStore(postgres_engine).read(answer_id)["stages"] == {}
    store.append(answer_id, "original", {"raw_content": "original", "claims": [999]})
    store.append(answer_id, "final", {"status": "abstained"})
    before = store.read(answer_id)
    postgres_engine.dispose()
    assert AgentStore(postgres_engine).read(answer_id) == before
    with pytest.raises(DBAPIError):
        store.append(answer_id, "original", {"claims": [0]})
    with pytest.raises(DBAPIError):
        with postgres_engine.begin() as conn:
            conn.execute(
                text("UPDATE agent_evidence SET payload='{}' WHERE id=:id"),
                {"id": answer_id},
            )
    with pytest.raises(DBAPIError):
        with postgres_engine.begin() as conn:
            conn.execute(
                text("DELETE FROM agent_answer_stages WHERE answer_id=:id"),
                {"id": answer_id},
            )


def test_saved_answer_survives_actual_api_process_restart(postgres_engine):
    import os
    import socket
    import subprocess
    import sys
    import time

    import httpx

    store = AgentStore(postgres_engine)
    answer_id = store.begin(
        {
            "question": "development restart",
            "bundle": {"evidence_kind": "development-fixture"},
        }
    )
    store.append(
        answer_id, "original", {"raw_content": "original unchanged", "draft": {}}
    )
    store.append(answer_id, "final", {"status": "abstained"})
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    env = {**os.environ, "VISIONQ_ANALYTICS_API_TOKEN": "restart-test-token"}
    env.pop("VISIONQ_API_EMBEDDING_BACKEND", None)
    env.pop("VISIONQ_AGENT_CONFIG", None)
    results = []
    for _ in range(2):
        process = subprocess.Popen(
            [
                sys.executable,
                "-m",
                "uvicorn",
                "api.main:app",
                "--host",
                "127.0.0.1",
                "--port",
                str(port),
                "--log-level",
                "error",
            ],
            env=env,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        try:
            with httpx.Client(trust_env=False, timeout=2) as client:
                for attempt in range(100):
                    try:
                        if (
                            client.get(f"http://127.0.0.1:{port}/health").status_code
                            == 200
                        ):
                            break
                    except httpx.HTTPError:
                        pass
                    if process.poll() is not None:
                        raise AssertionError("API process failed to start")
                    time.sleep(0.05)
                response = client.get(
                    f"http://127.0.0.1:{port}/agent/answers/{answer_id}",
                    headers={"Authorization": "Bearer restart-test-token"},
                )
                assert response.status_code == 200
                results.append(response.json())
        finally:
            process.terminate()
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait(timeout=5)
    assert results[0] == results[1]
    assert results[1]["stages"]["original"]["raw_content"] == "original unchanged"
