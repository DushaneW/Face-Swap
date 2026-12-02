from __future__ import annotations

import shutil
import tempfile
import threading
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from faceswap import __version__
from faceswap.core.config import AppConfig
from faceswap.core.errors import FaceSwapError
from faceswap.models import REQUIRED
from faceswap.pipeline.engine import Engine
from faceswap.server.context import COOKIE, ApiError, AppContext, gpu_name
from faceswap.server.routes import ROUTERS
from faceswap.server.state import SessionStore

WEB_DIR = Path(__file__).resolve().parent.parent / "web"
# the UI sets inline style attributes and shows data:/blob: thumbnails, nothing is loaded from elsewhere
CSP = (
    "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; "
    "img-src 'self' data: blob:; media-src 'self' blob:; connect-src 'self'; "
    "object-src 'none'; base-uri 'none'; frame-ancestors 'none'"
)


def create_app(
    engine: Engine, config: AppConfig | None = None, *, workdir: Path | None = None, warmup: bool = True
) -> FastAPI:
    config = config or engine.config
    root = workdir or Path(tempfile.mkdtemp(prefix="faceswap_"))

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        if warmup:  # loading sessions and initialising CUDA takes seconds; do it before the first click
            present = [k for k in REQUIRED if engine.store.is_present(k)]
            threading.Thread(target=engine.pool.warmup, args=(present,), name="faceswap-warmup", daemon=True).start()
        yield
        if workdir is None:  # uploads and results only live as long as the server
            shutil.rmtree(root, ignore_errors=True)

    app = FastAPI(
        title="Face Swap",
        version=__version__,
        docs_url="/api/docs",
        redoc_url=None,
        openapi_url="/api/openapi.json",
        lifespan=lifespan,
    )
    app.state.ctx = AppContext(engine=engine, config=config, sessions=SessionStore(root), gpu=gpu_name())

    @app.exception_handler(ApiError)
    async def _api_error(_: Request, exc: ApiError) -> JSONResponse:
        return JSONResponse({"error": exc.code}, status_code=exc.status)

    @app.exception_handler(FaceSwapError)
    async def _engine_error(_: Request, exc: FaceSwapError) -> JSONResponse:
        return JSONResponse({"error": exc.code}, status_code=400)

    for router in ROUTERS:
        app.include_router(router)

    @app.get("/files/{sid}/{key}", include_in_schema=False)
    def files(sid: str, key: str, request: Request) -> FileResponse:
        s = app.state.ctx.sessions.get(sid)
        if not s or request.cookies.get(COOKIE) != sid or key not in s.files:
            raise HTTPException(404)
        return FileResponse(s.files[key])

    @app.get("/", include_in_schema=False)
    def index() -> FileResponse:
        return FileResponse(WEB_DIR / "index.html", headers={"Cache-Control": "no-cache"})

    @app.middleware("http")
    async def headers(request: Request, call_next):
        response = await call_next(request)
        if request.url.path.startswith("/static/"):
            response.headers["Cache-Control"] = "no-cache"
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("Referrer-Policy", "no-referrer")
        response.headers.setdefault("Content-Security-Policy", CSP)
        return response

    app.mount("/static", StaticFiles(directory=WEB_DIR), name="static")
    return app
