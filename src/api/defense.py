"""Serve the private React build and the existing API from one loopback endpoint."""

import os
from pathlib import Path

from starlette.applications import Starlette
from starlette.responses import FileResponse
from starlette.routing import Mount, Route
from starlette.staticfiles import StaticFiles

from api.main import app as api

WEB = Path(os.environ.get("VISIONQ_WEB_ROOT", "/opt/visionq-defense/web"))


async def public_asset(request):
    return FileResponse(WEB / request.url.path.lstrip("/"))


async def dashboard(request):
    return FileResponse(WEB / "index.html")


app = Starlette(
    lifespan=lambda _: api.router.lifespan_context(api),
    routes=[
        Route("/", dashboard),
        *[
            Route(path, public_asset)
            for path in (
                "/visionq.png",
                "/surface-study.webp",
                "/inter.woff2",
                "/icons/lucide.svg",
                "/INTER-LICENSE.txt",
                "/icons/LICENSE.txt",
            )
        ],
        Mount("/assets", StaticFiles(directory=WEB / "assets")),
        Mount("/api", api),
        Mount("/", api),
    ],
)
