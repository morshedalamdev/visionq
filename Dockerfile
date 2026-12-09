FROM node:24-alpine@sha256:c20202e30389495313c0525dea9595a486ff2b09dda6bdf40bf95706e2498a54 AS web
WORKDIR /web
COPY src/web/package*.json ./
RUN npm ci --no-audit --no-fund
COPY src/web/ ./
RUN npm run build

FROM ghcr.io/astral-sh/uv:0.13.8@sha256:5cc1805e2426484abca4ad46ea783bab281fdb225fd82d8ce6d66a81254bac85 AS uv
FROM python:3.13-slim@sha256:168d3a5d10f2152f8e8d77b6843ac82c22a846cfefeef7afdf9aa630404e82a7
WORKDIR /app
ENV PYTHONPATH=/app/src PATH="/app/.venv/bin:$PATH" PYTHONDONTWRITEBYTECODE=1
COPY pyproject.toml uv.lock ./
RUN --mount=from=uv,source=/uv,target=/bin/uv uv sync --locked --no-dev --no-cache
COPY alembic.ini ./
COPY migrations/ migrations/
COPY src/chat/ src/chat/
COPY src/api/ src/api/
COPY src/storage/ src/storage/
COPY src/retrieval/ src/retrieval/
COPY docs/help/ docs/help/
COPY --from=web /web/dist/ src/web/dist/
COPY src/worker/ src/worker/
RUN install -d -m 0700 -o 10001 -g 10001 /var/lib/visionq/artifacts
USER 10001:10001
CMD ["uvicorn", "api.main:create_app", "--factory", "--host", "0.0.0.0", "--port", "8000"]
