#!/bin/sh
# Run from the repository root. Use a free loopback port and a fresh project.
set -eu
export COMPOSE_PROJECT_NAME="visionq-m2t2-$(openssl rand -hex 4)"
export VISIONQ_DB_PASSWORD="$(openssl rand -hex 24)"
export VISIONQ_PORT="${VISIONQ_PORT:-18228}"
export NODE_PATH="${NODE_PATH:-$HOME/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules}"
echo "Disposable project $COMPOSE_PROJECT_NAME"
trap 'docker compose stop >/dev/null' EXIT
docker compose build workspace
docker compose up -d --wait workspace
docker compose exec -T workspace alembic upgrade head
docker compose exec -T workspace python -m storage.fixture
ids=$(node tests/integration/durable-batches.cjs "http://127.0.0.1:$VISIONQ_PORT")
echo "$ids"
batch=$(echo "$ids" | node -pe 'JSON.parse(require("fs").readFileSync(0)).batch_id')
race=$(echo "$ids" | node -pe 'JSON.parse(require("fs").readFileSync(0)).race_batch_id')
docker compose restart db workspace
docker compose up -d --wait workspace
docker compose exec -T workspace python - interrupt "$batch" "$race" < tests/integration/lease-recovery.py
docker compose up -d worker
docker compose exec -T workspace python - verify "$batch" "$race" < tests/integration/lease-recovery.py
