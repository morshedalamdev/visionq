# VisionQ v1.0.0

VisionQ is an open-source research application for industrial surface defect inspection. It combines a reproducible image data pipeline, a YOLO11n detector and a private web dashboard for exploring inspection results and asking questions grounded in stored evidence.

This branch documents the v1.0.0 application deployed on Azure at [`c3cc18f`](https://github.com/morshedalamdev/visionq/tree/c3cc18fa9da62ac15a6da6d7bcac3e1a06772496). Use the full commit SHA when you need the exact deployed source.

## What you can do

| Feature | What it provides |
| --- | --- |
| Prepare a dataset | Inventory NEU-DET images and annotations, check data quality, review duplicate candidates, and export versioned train, validation and test splits. |
| Inspect an image | Upload a PNG or JPEG and, with a registered YOLO11n checkpoint, run inspection and view predicted defect boxes on the original image. Uploads and inspection results are recorded separately. |
| Browse and compare results | Reopen uploaded images, inspection groups and saved answers. Review dataset quality and compare persisted runs using scoped counts, denominators and evaluation metrics where available. |
| Ask questions about evidence | Submit an approved question through the operator assistant. The configured assistant uses read-only MCP tools and document retrieval to support answers, cites evidence and saves the result. |
| Reproduce and recover runs | Use manifests, checksums, immutable evaluation records and catalog backup and restore commands to track where results came from. |

VisionQ was evaluated on labeled NEU-DET steel surface images. A detection is a model prediction. Use the [detector evaluation](docs/research/m3t2-real-evaluation.md) to interpret measured precision, recall and average precision.

## Stack

| Layer | Technology |
| --- | --- |
| Interface | React 19, TypeScript and Vite |
| API and worker | Python 3.11, FastAPI, Typer, SQLAlchemy and Alembic |
| Storage and retrieval | PostgreSQL 16, pgvector and content-addressed files. Azure Blob Storage is used for authorized backups. |
| Vision | Ultralytics YOLO11n and PyTorch |
| AI and evidence | Qwen3-4B-Instruct-2507, EmbeddingGemma-300M, separate vLLM services, retrieval-augmented generation (RAG) and a read-only Model Context Protocol (MCP) server |
| Delivery | Docker Compose, uv, npm and GitHub Actions. The reference deployment uses a private Azure VM with an SSH tunnel. |

## Quick start on your machine

This setup starts PostgreSQL, FastAPI and the React dashboard. A new database starts empty. It needs no Azure account, private data, model weights or inference containers.

**Prerequisites:** Git, a running Docker Engine or Docker Desktop with Compose v2, Node.js 24 (the CI version) and npm. Install uv as well if you want to run the Python CLI or tests directly.

Clone the branch and prepare the local environment:

```sh
git clone --branch v1.0.0 --single-branch https://github.com/morshedalamdev/visionq.git
cd visionq
cp .env.example .env
mkdir -p artifacts/m1t2-live
```

In `.env`, replace the sample `POSTGRES_PASSWORD` and `VISIONQ_ANALYTICS_API_TOKEN` with your own local values. Keep `VISIONQ_EVIDENCE_API_TOKEN` empty for this setup. The sample `ARTIFACT_DIR` points to the directory created above. Use that token to sign in to the dashboard.

Start the database, apply migrations and start the API from the repository root:

```sh
docker compose up -d --wait db
docker compose build worker
docker compose run --rm worker alembic upgrade head
docker compose up -d --wait api
curl -fsS http://127.0.0.1:8000/ready
```

The readiness request should return `{"status":"ready"}`. In a second terminal, from the repository root:

```sh
cd src/web
npm ci
npm run dev -- --strictPort
```

Open **[the local dashboard](http://127.0.0.1:5173/#app/overview)** and enter the value of `VISIONQ_ANALYTICS_API_TOKEN`. Vite forwards `/api` to FastAPI. Sign in and browse the workspace on a fresh instance. History and analytics populate once you import data and record runs. The dashboard enables image inspection after a detector is configured, and the assistant requires the corresponding evidence and model services.

Stop Vite with Ctrl+C and run `docker compose down` from the repository root. Compose keeps the database volume and the host artifact directory for the next run.

## Run the detector and AI assistant

The repository contains the source and synthetic test fixtures. Obtain your own authorized copies of the dataset and model weights. The reference VM's database, image artifacts, checkpoint, model snapshots, tokens and private research evidence are separate from Git.

1. **Dataset and history.** Follow the [dataset specification](docs/research/dataset-specification.md) and [catalog runbook](docs/operations/catalog-runbook.md) to validate source files, import a reviewed release and verify the registered artifacts.
2. **Image inspection.** Train or supply a compatible, authorized YOLO11n checkpoint with its matching metadata and artifact paths. The [training record](docs/research/m3t1-real-training.md), [inference runbook](docs/operations/inference-runbook.md) and [detector image recipe](deploy/Dockerfile.detector) describe the reference setup. Enable inspection in the API deployment and configure a registered model ID.
3. **Generation and embeddings.** Use the [model overlay](compose.t3.yaml) as a reference for separate private vLLM generation and embedding endpoints. It expects a prebuilt CPU image and mounted model snapshots. Check host architecture, memory and the configured paths before using that overlay. See the [model checklist](docs/operations/m1t3-deployment-checklist.md) and [source inventory](docs/research/source-inventory.md) for model identities.
4. **Retrieval and tool access.** Build the document index with the embedding profile you will serve. Follow the [retrieval runbook](docs/operations/retrieval-runbook.md) and [MCP runbook](docs/operations/mcp-runbook.md) for the corpus, citations, read-only database role and service configuration. The [private deployment record](docs/operations/full-azure-deployment.md) shows how these components were wired on Azure.

Keep the dashboard and API on loopback or behind an authorized private tunnel. Keep PostgreSQL, MCP and the model endpoints on the internal network. Supply your own operator token at runtime and keep it out of source, screenshots and frontend build settings. The operator interface is designed for private access.

## Repository layout

| Path | Contents |
| --- | --- |
| [`src/worker`](src/worker) | CLI, validation, dataset preparation, training, evaluation, inference and recovery |
| [`src/api`](src/api) and [`src/web`](src/web) | FastAPI endpoints and the React operator dashboard |
| [`src/analytics`](src/analytics), [`src/retrieval`](src/retrieval) and [`src/mcp_server`](src/mcp_server) | Scoped metrics, snapshots, document index and read-only tools |
| [`src/agent`](src/agent), [`src/model_client`](src/model_client) and [`src/benchmark`](src/benchmark) | Agent workflow, model adapters and benchmark tooling |
| [`migrations`](migrations), [`deploy`](deploy) and [`tests`](tests) | Database schema history, service and release scripts, and tests |
| [`docs`](docs) | Architecture, runbooks, research methods and results |

## Run the checks

From the repository root:

```sh
uv python install 3.11.17
uv sync --locked
uv run --locked visionq info
uv run --locked ruff check src tests migrations
uv run --locked ruff format --check src tests migrations
uv run --locked python -m pytest -q tests/unit
```

From `src/web`, run `npm ci` if needed, then `npm test` and `npm run build`. The [release verification guide](docs/operations/release-verification.md) describes the GitHub Actions gates and the stricter database and detector checks with private artifacts.

## Research results and limits

The detector's frozen held-out evaluation covered 252 NEU-DET images. It reported AP50 of 0.728 and AP50–95 of 0.434 under the documented protocol. Performance varies by class. See the [detector evaluation](docs/research/m3t2-real-evaluation.md) for settings, per-class results and failure analysis.

The 48-question comparison of document RAG, tool-assisted answers and evidence verification was executed and closed as **inconclusive**. The [held-out report](docs/operations/m5t4-heldout-results.md) describes timeouts, context limits and why the run could not establish a benefit from verification. Disconnected restart of both model services together was deferred in v1.0.0.

## License and contributions

VisionQ's original source is licensed under [GNU AGPL v3.0 only](LICENSE). Datasets, model weights and third-party assets keep their own terms. Review the [source inventory](docs/research/source-inventory.md) before use or redistribution.

For a bug report, include the commit SHA, platform, steps to reproduce and relevant logs with tokens and private data removed.
