# Local development

## Local HTTP contract

| GET path | Expected response |
|---|---|
| `/health/live` | 200 `{"status":"alive"}` even when PostgreSQL is unavailable |
| `/health/ready` | 200 `{"status":"ready"}` only when PostgreSQL answers, the Alembic revision matches the application head and the baseline columns are readable. Otherwise 503 `{"status":"not_ready"}`. |
| `/api/v1/dev/fixture` | 200 `{"id":"timber-001","label":"Synthetic timber"}` after loading. Before loading, a migrated database returns 404. A database error returns 503. |

## Start from a clean checkout

Use the repository root on the 16 GiB M4 Mac. Start Docker Desktop with
Linux containers, BuildKit and Compose v2.20 or newer. Have a POSIX shell,
OpenSSL, curl, a browser and a free TCP port 8020. The first build needs
access to Docker Hub, GHCR, PyPI and npm. Docker supplies Python 3.13,
uv, Node 24, npm and PostgreSQL 19. No host language tooling, private
files, model weights or Azure access are needed.

Use one shell for the following commands. Generate the local password once
per new database. Keep the ignored `.env` while retaining its volume.
The guard preserves an existing file. If one already exists, make sure
it defines `VISIONQ_DB_PASSWORD` for this project.

```sh
test -e .env || (umask 077 && printf 'VISIONQ_DB_PASSWORD=%s\n' "$(openssl rand -hex 24)" > .env)
export COMPOSE_PROJECT_NAME="visionq-v2-smoke-$(openssl rand -hex 4)"
docker compose build
docker compose up -d --wait
docker compose ps
```

The unique project name gives this smoke run a fresh database and networks.
For repeated development, use `export COMPOSE_PROJECT_NAME=visionq-v2-dev`
instead and keep the same name on subsequent runs. Use
`export VISIONQ_PORT=8021` before startup if needed and adjust the URLs below.
The build uses `uv sync --locked` and `npm ci`, type-checks TypeScript and
bundles the frontend. FastAPI serves the built shell and API on one origin.
Rebuild after source edits with `docker compose up -d --build --wait`.

## Verify a fresh database

Run the following once after startup. This script checks the loopback binding
and PostgreSQL port isolation, checks liveness and pre-migration 503, applies
Alembic, checks readiness and the empty fixture response, loads the same row
twice, checks its JSON and verifies the root HTML.

```sh
sh tests/integration/bootstrap.sh
```

Open [the workspace](http://127.0.0.1:8020/) in a browser. Expect **Ready**,
Inspection and Chat side by side, and **Synthetic timber** with ID
`timber-001`. At 760 px or narrower, switch between the two views.
The status refresh button repeats the checks. Inspection supports local image selection and review. The Submit client sends
`POST /api/v1/batches` with an `Idempotency-Key` header, a `defect_type`
field and ordered, repeated `files` parts. A 202 response supplies
`batch_id`. PostgreSQL stores the ordered batch before acceptance. A separate worker reads
private originals and publishes fixture outcomes to the same batch. The local
Compose stack uses a single configured development caller. Chat generation is disabled. The fixture is a synthetic database record with no photo or model
output. The script checks HTML, so confirm the rendered UI separately.

### Individual commands

These are the manual equivalent of the script. On an existing volume, skip
the initial 503 and 404 expectations if already migrated or seeded.
Compose waits for workspace liveness to allow the operator to migrate
an empty database. The separate readiness probe checks the schema.

```sh
curl -i http://127.0.0.1:8020/health/live
curl -i http://127.0.0.1:8020/health/ready
docker compose exec -T workspace alembic upgrade head
docker compose exec -T workspace alembic current
curl -i http://127.0.0.1:8020/health/ready
curl -i http://127.0.0.1:8020/api/v1/dev/fixture
docker compose exec -T workspace python -m storage.fixture
curl -i http://127.0.0.1:8020/api/v1/dev/fixture
```

The baseline is `v2_0001`. Batch intake starts at `v2_0002`. Saved results and individual retry require `v2_0003`. Use a new Alembic revision for subsequent
schema changes. The final request returns HTTP 200 and this body.

```json
{"id":"timber-001","label":"Synthetic timber"}
```

If readiness stays at 503, check `docker compose logs db workspace` and
`docker compose exec -T workspace alembic current`. Verify that the database
password belongs to the volume and the revision matches the application.

## Saved inspection results

Open a batch from the workspace using its saved ID or bookmark `/?batch=<uuid>`.
The workspace reads `GET /api/v1/batches/{id}`. Counts and ordered items share
a PostgreSQL statement snapshot. The same rows are available from the
`/items` endpoint. Each item supplies owner-scoped original and available
overlay URLs, saved detections, state and retry eligibility.

For a recoverable failure the workspace posts to
`/api/v1/batches/{id}/items/{item_id}/retry` with the failed attempt ID
as its Idempotency-Key. A 202 receipt identifies the newly reserved attempt.
Replays return that acceptance receipt even after the worker finishes.
Read the batch to see its current state. A new operator retry receives a
fresh lease-recovery budget while keeping the lifetime attempt count.

## Stop

For a disposable smoke run, confirm the project name in the same shell.
The following command deletes only that project's containers, networks
and database volume. Keep the guard so a regular development database survives.

```sh
case "$COMPOSE_PROJECT_NAME" in
  visionq-v2-smoke-*) docker compose down --volumes ;;
  *) docker compose down ;;
esac
```

For routine development, `docker compose down` keeps the database.

## Approved help retrieval

From the project root, run these commands against the local Compose stack
after building the workspace image.

```sh
docker compose exec -T workspace alembic upgrade head
docker compose exec -T workspace python -m retrieval.index
docker compose exec -T workspace python -m retrieval 'When can I retry an individual failed image?'
```

The Python entry point is `retrieval.retrieve(question)`. The CLI prints the same
result as JSON. An evidence result contains up to three ranked passages, each
with document ID, section ID, revision, document title, heading and passage text.
For example, the retry question returns `recovery#retry@r2`. A no-evidence result
contains `"outcome": "no_evidence"` and an empty passage list.

Keep Markdown revisions under `docs/help/published/<document-id>/rN.md`.
Use one document title and section headings such as `## Image capture {#capture}`.
Keep the section ID when editing a heading. Place material awaiting review under
`docs/help/drafts/`. To activate reviewed changes, add a new revision, set its
document entry in `docs/help/active.toml`, rebuild the image and rerun the
index command. The manifest lists the whole active corpus. A single transaction
switches every entry. Re-indexing reuses unchanged revisions. An attempt to change
the bytes of an already indexed revision fails and rolls back the switch.

Search uses PostgreSQL English full-text search over section headings and
passage bodies. After a small set of question and synonym normalizations,
all remaining non-stopword terms must match one active passage, including any
unfamiliar subject. A question containing only generic workspace terms such
as “image” also yields no evidence. Matching passages are ranked by cover
density with higher weight for headings. This conservative lexical rule can
abstain on paraphrases with vocabulary outside the corpus.

Run the three PostgreSQL checks with the source corpus mounted read-only so
the fixture can exercise a draft. Its temporary revision switches roll back.

```sh
docker compose run --rm --no-deps -T -v ./docs/help:/app/docs/help:ro workspace python - < tests/integration/help-retrieval.py
```

## Local text Chat API

After migration and help indexing, create a conversation with
`POST /api/v1/conversations`. Send `{"text":"What is the maximum file size?"}`
to `POST /api/v1/conversations/{id}/messages` with a unique `Idempotency-Key`.
Reopen the conversation with `GET /api/v1/conversations/{id}`. Access uses
the same configured local caller as inspection. Render the answer as text.
Each turn includes its position, stable ID, retrieved references and checked
sources. Reusing a key returns the saved turn. Changing its text returns 409.
To request a fresh attempt after a recorded generation error, use a new key.

The workspace sends the private adapter at most two previous question/answer
pairs, the current question and up to three current published passages. The
M4 fixture returns approved passage text. “Can you repeat that?” retrieves
the previous topic again. “Does my uploaded image have a knot?” exercises the
fixed inspection redirect. These are deterministic integration examples.
Model integration and semantic routing qualification remain open.

To exercise the three API scenarios on a disposable local Compose project,
use the database password and project setup above, then run:

```sh
export VISIONQ_CHAT_FIXTURE_PROBES=1
docker compose build workspace
docker compose up -d --wait --pull never
docker compose exec -T workspace alembic upgrade head
docker compose exec -T workspace python -m retrieval.index
docker compose exec -T workspace python - < tests/integration/chat-turns.py
docker compose logs generation
```

The probe setting enables synthetic fault responses and history digests
for this test run. Compare the follow-up history digest printed by the
test with the digest emitted by the fixture.
