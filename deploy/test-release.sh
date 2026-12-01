#!/usr/bin/env bash
# Strict local gate. Requires the locked detector runtime and private test artifacts.
set -euo pipefail
cd "$(dirname "$0")/.."
umask 077
if [[ -n "$(git status --porcelain)" ]]; then
  echo "Release acceptance requires a clean committed candidate" >&2
  exit 1
fi
revision=$(git rev-parse HEAD)
echo "Testing candidate $revision"
export VISIONQ_T4_ENV_DIR
VISIONQ_T4_ENV_DIR=$(mktemp -d)
# Each invocation owns only its two disposable projects and env files.
suffix=$(basename "$VISIONQ_T4_ENV_DIR" | tr '[:upper:]' '[:lower:]' | tr -cd 'a-z0-9' | cut -c1-16)
source_name="rc-src-$suffix"
restore_name="rc-restore-$suffix"
cleanup() {
  for name in "$restore_name" "$source_name"; do
    if [[ -f "$VISIONQ_T4_ENV_DIR/visionq-t4-$name.env" ]]; then
      deploy/t4-postgres.sh down "$name"
    fi
  done
  rm -f "$VISIONQ_T4_ENV_DIR/results.xml"
  rmdir "$VISIONQ_T4_ENV_DIR"
}
trap cleanup EXIT
deploy/t4-postgres.sh up "$source_name"
deploy/t4-postgres.sh up "$restore_name"
. "$VISIONQ_T4_ENV_DIR/visionq-t4-$source_name.env"
export VISIONQ_DATABASE_URL="$VISIONQ_T4_URL"
. "$VISIONQ_T4_ENV_DIR/visionq-t4-$restore_name.env"
export VISIONQ_RESTORE_DATABASE_URL="$VISIONQ_T4_URL"
unset VISIONQ_T4_URL VISIONQ_T4_PASSWORD
export VISIONQ_REQUIRE_T4_TESTS=1 VISIONQ_T4_SCHEMA_TEST=1 VISIONQ_T4_RESTORE_TEST=1
.venv/bin/ruff check src tests migrations
.venv/bin/ruff format --check src tests migrations
.venv/bin/python -m pytest -q -rs --junitxml="$VISIONQ_T4_ENV_DIR/results.xml"
.venv/bin/python - "$VISIONQ_T4_ENV_DIR/results.xml" <<'PYTHON'
import sys
import xml.etree.ElementTree as ET

cases = ET.parse(sys.argv[1]).findall(".//testcase")
private = [case for case in cases if case.get("name") == "test_real_checkpoint_api_recovery"]
if len(private) != 1 or any(case.find(tag) is not None for case in cases for tag in ("failure", "error", "skipped")):
    raise SystemExit("Release gate requires every test and one passing real-checkpoint recovery test")
print(f"{len(cases)} tests passed, including test_real_checkpoint_api_recovery")
PYTHON
(cd src/web && npm test && npm exec -- tsc -b && VITE_API_BASE_URL=/api npm run build)
