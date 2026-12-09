"""Exercise the existing ASGI app with a second local caller against the same DB."""
import os
import socket
import subprocess
import sys
import time
from urllib.error import HTTPError
from urllib.request import Request, urlopen

batch, item = sys.argv[1:]
with socket.socket() as listener:
    listener.bind(("127.0.0.1", 0))
    listener.listen()
    port = listener.getsockname()[1]
    process = subprocess.Popen(
        ["uvicorn", "api.main:create_app", "--factory", "--fd", str(listener.fileno())],
        pass_fds=(listener.fileno(),), env={**os.environ, "VISIONQ_LOCAL_CALLER": "qa-other-fixture-caller"},
    )
    try:
        root = f"http://127.0.0.1:{port}"
        for _ in range(50):
            try:
                with urlopen(root + "/health/live", timeout=.2):
                    break
            except OSError:
                time.sleep(.1)
        base = root + "/api/v1/batches/" + batch
        for suffix in ("", "/items", f"/items/{item}/original", f"/items/{item}/overlay", f"/items/{item}/retry"):
            request = Request(base + suffix, method="POST" if suffix.endswith("retry") else "GET",
                              headers={"Idempotency-Key": "foreign-owner-check"})
            try:
                urlopen(request, timeout=3).close()
            except HTTPError as exc:
                assert exc.code == 404, exc
            else:
                raise AssertionError("Foreign caller accessed " + suffix)
        print("Foreign caller received 404 for summary, items, original, overlay and retry.")
    finally:
        process.terminate()
        process.wait(timeout=5)
