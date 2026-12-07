#!/bin/sh
# Run at the repository root after starting a new disposable Compose project.
set -eu
address=$(docker compose port workspace 8000)
case "$address" in
    127.0.0.1:*) echo "Workspace $address" ;;
    *) echo "Expected IPv4 loopback, got $address" >&2; exit 1 ;;
esac
db_id=$(docker compose ps -q db)
bindings=$(docker inspect --format '{{len .HostConfig.PortBindings}}' "$db_id")
test "$bindings" = 0 || { echo "Unexpected published database port" >&2; exit 1; }
echo "PostgreSQL has no published ports"

check() {
    actual=$(curl --noproxy '*' -sS --max-time 10 -w ' %{http_code}' "http://$address$1")
    echo "$1 $actual"
    test "$actual" = "$2" || { echo "Expected $2" >&2; exit 1; }
}

check /health/live '{"status":"alive"} 200'
check /health/ready '{"status":"not_ready"} 503'
docker compose exec -T workspace alembic upgrade head
check /health/ready '{"status":"ready"} 200'
check /api/v1/dev/fixture '{"detail":"Fixture not loaded"} 404'
docker compose exec -T workspace python -m storage.fixture
docker compose exec -T workspace python -m storage.fixture
check /api/v1/dev/fixture '{"id":"timber-001","label":"Synthetic timber"} 200'
curl --noproxy '*' -fsS "http://$address/" | grep -q '<title>VisionQ · Workspace</title>'
echo "Open http://$address/ to verify the rendered shell"
