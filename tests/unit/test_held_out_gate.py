import asyncio
import hashlib
import json
from types import SimpleNamespace

import pytest

from analytics.metrics import content_sha256
from benchmark.experiment import run_held_out


@pytest.mark.parametrize(
    "changed", ["file", "profile", "question", "snapshot", "index"]
)
def test_drift_stops_before_generator(tmp_path, changed):
    question = "scheduled question"
    pin = {"retrieval_index_id": "held-index", "corpus_version_id": "held-corpus"}
    payload = {
        "pinned_retrieval": pin,
        "scope_set": [
            {"evidence": {"provenance": {"dataset": {"evidence_kind": "released"}}}}
        ],
    }
    item = {
        "text_sha256": hashlib.sha256(question.encode()).hexdigest(),
        "snapshot_id": "scope",
        "snapshot_sha256": content_sha256(payload),
    }
    manifest = {
        "format": "visionq-private-study-freeze-v1",
        "development_verified": True,
        "execution_profile_sha256": "profile",
        "model": "generator",
        "revision": "rev",
        "retrieval_index_id": "other" if changed == "index" else "held-index",
        "corpus_version_id": "held-corpus",
        "questions": {f"T{i:02}": item for i in range(1, 49)},
    }
    path = tmp_path / "freeze.json"
    path.write_text(json.dumps(manifest))
    snapshot = {
        "payload": payload,
        "id": "scope",
        "payload_sha256": item["snapshot_sha256"],
    }
    if changed == "snapshot":
        snapshot["payload"]["scope_set"].clear()
    with pytest.raises(ValueError):
        asyncio.run(
            run_held_out(
                snapshot,
                "T01",
                question + "!" if changed == "question" else question,
                SimpleNamespace(model="generator", revision="rev"),
                None,
                None,
                manifest_path=path,
                manifest_sha256="wrong"
                if changed == "file"
                else hashlib.sha256(path.read_bytes()).hexdigest(),
                execution_profile_sha256="changed"
                if changed == "profile"
                else "profile",
            )
        )
