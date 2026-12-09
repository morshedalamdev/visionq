from pathlib import Path

from alembic.config import Config
from alembic.runtime.migration import MigrationContext
from alembic.script import ScriptDirectory
from fastapi import FastAPI, HTTPException
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from api.chat import router as chat_router
from api.batches import router
from api.results import router as results_router
from storage.database import engine
from storage.fixture import FIXTURE_ID

ROOT = Path(__file__).resolve().parents[2]


class Fixture(BaseModel):
    id: str
    label: str


def create_app() -> FastAPI:
    app = FastAPI(title="VisionQ development", version="0.1.0")
    scripts = ScriptDirectory.from_config(Config(str(ROOT / "alembic.ini")))
    expected = scripts.get_current_head()

    @app.get("/health/live")
    def live():
        return {"status": "alive"}

    @app.get("/health/ready", responses={503: {"description": "Database or schema unavailable"}})
    def ready():
        try:
            with engine.connect() as db:
                heads = MigrationContext.configure(db).get_current_heads()
                if heads == (expected,):
                    db.execute(text("SELECT id, label FROM dev_fixtures LIMIT 0"))
                    return {"status": "ready"}
        except SQLAlchemyError:
            pass
        return JSONResponse({"status": "not_ready"}, status_code=503)

    @app.get("/api/v1/dev/fixture", responses={
        404: {"description": "Fixture not loaded"},
        503: {"description": "Database unavailable"},
    })
    def fixture() -> Fixture:
        try:
            with engine.connect() as db:
                row = db.execute(
                    text("SELECT id, label FROM dev_fixtures WHERE id = :id"),
                    {"id": FIXTURE_ID},
                ).mappings().one_or_none()
        except SQLAlchemyError as exc:
            raise HTTPException(503, "Database unavailable") from exc
        if row is None:
            raise HTTPException(404, "Fixture not loaded")
        return Fixture.model_validate(row)

    app.include_router(chat_router)
    app.include_router(router)
    app.include_router(results_router)
    app.mount("/", StaticFiles(directory=ROOT / "src/web/dist", html=True), name="web")
    return app
