"""Private M4 fixture. Exact prompts select deterministic boundary cases."""
import hashlib
import json
import os
import time

from fastapi import FastAPI

app = FastAPI()


@app.post("/generate")
def generate(payload: dict):
    question = payload["question"]
    ref, text = next(iter(payload["passages"].items()))
    probes = os.environ.get("VISIONQ_CHAT_FIXTURE_PROBES") == "1"
    if probes:
        history_bytes = json.dumps(payload["history"], sort_keys=True).encode()
        print("fixture history sha256", hashlib.sha256(history_bytes).hexdigest(), flush=True)
    if probes and question == "What are the file size limits?":
        return dict(text="UNVALIDATED FIXTURE OUTPUT", sources=["unknown#section@r1"])
    if probes and question == "What are the pixel limits?":
        time.sleep(3)
    if probes and question == "Which file formats are supported?":
        time.sleep(0.4)
    if payload["history"] and question.casefold() == "can you repeat that?":
        text = f'You asked “{payload["history"][-1]["question"]}”. {text}'
    return dict(text=text, sources=[ref])
