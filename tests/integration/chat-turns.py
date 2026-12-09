"""Run inside the migrated workspace with the private fixture probes enabled."""
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from threading import Barrier
from urllib.error import HTTPError
from urllib.request import Request, urlopen

import psycopg


def call(path="", method="GET", question=None, key=None):
    data = json.dumps({"text": question}).encode() if question is not None else None
    headers = {"Content-Type": "application/json"}
    if key:
        headers["Idempotency-Key"] = key
    req = Request("http://localhost:8000/api/v1/conversations" + path,
                  data=data, method=method, headers=headers)
    with urlopen(req, timeout=12) as response:
        return json.load(response)


def conversation():
    return "/" + call(method="POST")["id"]


def send(path, question, key):
    return call(path + "/messages", "POST", question, key)


path = conversation()
question = "What is the maximum file size?"
first = send(path, question, "file-size")
follow = send(path, "Can you repeat that?", "repeat")
for turn in (first, follow):
    assert turn["outcome"] == "answered"
    assert turn["sources"] == turn["retrieved"] == ["inspection#bytes@r2"]
assert follow["answer"] == f'You asked “{question}”. {first["answer"]}'
assert call(path)["turns"] == [first, follow]
history = [{"question": question, "answer": first["answer"]}]
print("Follow-up fixture history:", history,
      "sha256:", hashlib.sha256(json.dumps(history, sort_keys=True).encode()).hexdigest())
print("Reopened linked turns:", json.dumps([first, follow], ensure_ascii=False))

path = conversation()
gate = Barrier(2)
question = "Which file formats are supported?"


def simultaneous(_):
    gate.wait(timeout=3)
    return send(path, question, "same")


with ThreadPoolExecutor(2) as pool:
    left, right = pool.map(simultaneous, range(2))
assert left == right == send(path, question, "same")
assert left["outcome"] == "answered" and left["position"] == 1
try:
    send(path, "Different text", "same")
except HTTPError as exc:
    assert exc.code == 409
else:
    raise AssertionError("Expected a conflict")
with psycopg.connect() as db:
    count = db.execute("SELECT count(*) FROM messages WHERE conversation_id=%s", (path[1:],)).fetchone()[0]
assert count == 1
print("Concurrent callers and later replay:", left, "database rows:", count)

path = conversation()
for index, (question, expected, answer) in enumerate([
    ("How do I watermark an image?", "abstained", "The approved VisionQ help has insufficient evidence for that question."),
    ("What are the file size limits?", "invalid_response", "The answer could not be verified. Please try again."),
    ("What are the pixel limits?", "unavailable", "Chat is temporarily unavailable. Please try again."),
    ("Does my uploaded image have a knot?", "redirect", "Choose View inspection results to review that image or batch."),
]):
    turn = send(path, question, str(index))
    assert (turn["outcome"], turn["answer"], turn["sources"]) == (expected, answer, [])
    assert bool(turn["retrieved"]) == (expected in {"invalid_response", "unavailable"})
    assert call(path)["turns"][-1] == turn == send(path, question, str(index))
    print("Caller, reopened turn and replay:", turn)
