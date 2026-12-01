#!/usr/bin/env bash
# Build a private application-only overlay from one committed revision.
set -euo pipefail
umask 077
if [[ $# != 2 ]]; then
  echo "usage: bash deploy/package-release.sh REV NEW_OUTPUT_DIRECTORY" >&2
  exit 2
fi
revision=$(git rev-parse --verify "$1^{commit}")
mkdir "$2"
output=$(cd "$2" && pwd)
stage=$(mktemp -d)
trap 'rm -rf "$stage"' EXIT
# Enumerate inputs. Local env files, screenshots and raw evidence stay outside staging.
git archive "$revision" -- src/api src/agent/service.py src/web/index.html \
  src/web/package.json src/web/package-lock.json src/web/src src/web/public \
  src/web/tsconfig.json src/web/tsconfig.app.json src/web/tsconfig.node.json \
  src/web/vite.config.ts | tar xf - -C "$stage"
(
  cd "$stage/src/web"
  npm ci --no-audit --no-fund
  VITE_API_BASE_URL=/api npm run build
)
mkdir -p "$stage/package/src/agent"
cp -R "$stage/src/api" "$stage/package/src/"
cp "$stage/src/agent/service.py" "$stage/package/src/agent/"
cp -R "$stage/src/web/dist" "$stage/package/web"
printf '%s\n' "$revision" > "$stage/package/SOURCE_COMMIT"
(
  cd "$stage/package"
  find src web -type f | LC_ALL=C sort | while IFS= read -r path; do shasum -a 256 "$path"; done > SHA256SUMS
  shasum -a 256 SOURCE_COMMIT >> SHA256SUMS
  shasum -a 256 -c SHA256SUMS
  # Only packaged application code and public assets are readable by the service UID.
  chmod -R u=rwX,go=rX src web
  chmod 644 SHA256SUMS SOURCE_COMMIT
  COPYFILE_DISABLE=1 tar czf "$output/application.tgz" src web SHA256SUMS SOURCE_COMMIT
)
(cd "$output" && shasum -a 256 application.tgz > application.sha256)
