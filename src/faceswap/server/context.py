from __future__ import annotations

import shutil
import subprocess
from dataclasses import dataclass, field
from pathlib import Path

from fastapi import Request, Response

from faceswap.core.config import AppConfig
from faceswap.core.errors import FaceSwapError
from faceswap.pipeline.engine import Engine
from faceswap.pipeline.video import VideoRenderer
from faceswap.server.state import JobManager, Session, SessionStore

COOKIE = "fs_sid"


class ApiError(FaceSwapError):
    def __init__(self, code: str, status: int = 400):
        super().__init__(code, code=code)
        self.status = status


def gpu_name() -> str | None:
    exe = shutil.which("nvidia-smi")
    if not exe:
        return None
    try:
        out = subprocess.run(
            [exe, "--query-gpu=name", "--format=csv,noheader"], capture_output=True, text=True, timeout=5
        )
        return out.stdout.strip().splitlines()[0] or None
    except Exception:
        return None


@dataclass
class AppContext:
    engine: Engine
    config: AppConfig
    sessions: SessionStore
    jobs: JobManager = field(default_factory=JobManager)
    gpu: str | None = None

    @property
    def renderer(self) -> VideoRenderer:
        return VideoRenderer(self.engine)


def ctx(request: Request) -> AppContext:
    return request.app.state.ctx


def session(request: Request, response: Response) -> Session:
    c = ctx(request)
    s = c.sessions.get(request.cookies.get(COOKIE))
    if s is None:
        s = c.sessions.create()
        response.set_cookie(COOKIE, s.id, httponly=True, samesite="strict")
    return s


def require_ready(c: AppContext, s: Session) -> None:
    if not s.consent:
        raise ApiError("consent", 403)
    if s.identity is None:
        raise ApiError("no_source")
    if c.jobs.busy():
        raise ApiError("busy", 409)


def safe_name(name: str | None) -> str:
    import re

    stem = re.sub(r"[^\w.\-]+", "_", Path(name or "file").name)[:80]
    return stem or "file"
