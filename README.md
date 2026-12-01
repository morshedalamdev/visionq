# VisionQ

VisionQ is a self-hosted industrial visual defect detection research project.
The Python worker inventories and validates NEU-DET, prepares reviewed releases,
and records YOLO11n training, evaluation and inference. FastAPI serves PostgreSQL
history, overlays and snapshot-based analytics to the React dashboard. A private Azure VM serves the released catalog, YOLO11n inspection, two self-hosted model services and saved answers. The operator dashboard uses a bearer token over an SSH loopback forward.

M1–M4 and M6.T1 have accepted deployment evidence. M5 closed as an executed, inconclusive comparison. The owner accepted the deployed v1.0 application at `c3cc18fa9da62ac15a6da6d7bcac3e1a06772496`, including UI V2 and its operator API. Software implementation is frozen. Two independent verification gates cover the same release revision.

See the [release verification guide](docs/operations/release-verification.md) and [M5 results](docs/operations/m5t4-heldout-results.md).

## Reproduce the foundation

Install uv, then run these commands from the repository root:

```sh
uv python install 3.11.17
uv sync --locked
uv run --locked visionq info
uv run --locked python -m worker info
uv run --locked python -m pytest -q
```

The two info commands should report the same application, version, interpreter
and platform. This foundation requires no model weights, dataset or cloud account.

## License

VisionQ's original source code is licensed under the
[GNU Affero General Public License, version 3 only](LICENSE).
Third-party software, model weights, and datasets retain their respective licenses.
