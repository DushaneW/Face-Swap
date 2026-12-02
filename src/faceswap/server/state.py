from __future__ import annotations

import shutil
import threading
import time
import uuid
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import numpy as np

from faceswap.core.errors import FaceSwapError
from faceswap.core.logging import get_logger
from faceswap.pipeline.engine import SourceIdentity

log = get_logger("server")


@dataclass
class SourceEntry:
    id: str
    name: str
    size: int
    status: str  # ok | no_face | unreadable | blocked | models_missing
    w: int = 0
    h: int = 0
    url: str | None = None
    preview: str | None = None  # data URL of the photo
    thumb: str | None = None  # data URL of the face crop
    identity: SourceIdentity | None = None

    def public(self) -> dict[str, Any]:
        return {k: v for k, v in self.__dict__.items() if k != "identity"}


@dataclass
class Session:
    id: str
    dir: Path
    consent: bool = False
    sources: dict[str, SourceEntry] = field(default_factory=dict)
    identity: SourceIdentity | None = None
    photo: dict[str, Any] | None = None  # + private "frame", "path"
    video: dict[str, Any] | None = None  # + private "path"
    reference: dict[str, Any] | None = None
    reference_embedding: np.ndarray | None = None
    photo_result: dict[str, Any] | None = None
    video_result: dict[str, Any] | None = None
    files: dict[str, Path] = field(default_factory=dict)
    last_seen: float = field(default_factory=time.time)

    def add_file(self, path: Path) -> str:
        key = uuid.uuid4().hex[:12] + path.suffix.lower()
        self.files[key] = path
        return f"/files/{self.id}/{key}"

    def rebuild_identity(self) -> None:
        self.identity = SourceIdentity.merge([s.identity for s in self.sources.values() if s.identity is not None])

    def public(self) -> dict[str, Any]:
        hide = {"frame", "path"}
        return {
            "consent": self.consent,
            "sources": [s.public() for s in self.sources.values()],
            "identity": self.identity.count if self.identity else 0,
            "photo": {k: v for k, v in self.photo.items() if k not in hide} if self.photo else None,
            "video": {k: v for k, v in self.video.items() if k not in hide} if self.video else None,
            "reference": self.reference,
            "photo_result": self.photo_result,
            "video_result": self.video_result,
        }


class SessionStore:
    def __init__(self, root: Path, ttl: float = 6 * 3600):
        self.root = root
        self.ttl = ttl
        self._sessions: dict[str, Session] = {}
        self._lock = threading.Lock()

    def get(self, sid: str | None) -> Session | None:
        s = self._sessions.get(sid or "")
        if s:
            s.last_seen = time.time()
        return s

    def create(self) -> Session:
        sid = uuid.uuid4().hex
        directory = self.root / sid
        directory.mkdir(parents=True, exist_ok=True)
        session = Session(sid, directory)
        with self._lock:
            self._evict()
            self._sessions[sid] = session
        return session

    def _evict(self) -> None:
        now = time.time()
        for sid in [sid for sid, s in self._sessions.items() if now - s.last_seen > self.ttl]:
            shutil.rmtree(self._sessions.pop(sid).dir, ignore_errors=True)
            log.info("evicted idle session %s", sid[:8])


class Job:
    def __init__(self, kind: str):
        self.id = uuid.uuid4().hex[:12]
        self.kind = kind
        self.state = "running"  # running | done | error | cancelled
        self.stage = "starting"  # models | processing | encoding
        self.progress = 0.0
        self.detail = ""
        self.result: dict[str, Any] | None = None
        self.error: str | None = None
        self.preview: bytes | None = None
        self.preview_seq = 0
        self.cancel = False
        self.started = time.time()
        self.finished: float | None = None

    def set_preview(self, jpeg: bytes) -> None:
        self.preview = jpeg
        self.preview_seq += 1

    def public(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "kind": self.kind,
            "state": self.state,
            "stage": self.stage,
            "progress": round(self.progress, 4),
            "detail": self.detail,
            "result": self.result,
            "error": self.error,
            "preview": self.preview_seq,
            "elapsed": round((self.finished or time.time()) - self.started, 2),
        }


class JobManager:
    def __init__(self, keep: int = 50):
        self._jobs: dict[str, Job] = {}
        self._keep = keep
        self._lock = threading.Lock()

    def get(self, jid: str) -> Job | None:
        return self._jobs.get(jid)

    def running(self, kind: str | None = None) -> Job | None:
        return next((j for j in self._jobs.values() if j.state == "running" and (kind is None or j.kind == kind)), None)

    def busy(self) -> bool:
        return any(j.state == "running" and j.kind != "models" for j in self._jobs.values())

    def start(self, job: Job, work: Callable[[Job], None], *, exclusive: bool = False) -> Job | None:
        """Run `work` on a thread. With `exclusive`, returns None instead if a GPU job is already running."""

        def run() -> None:
            try:
                work(job)
                job.state = "cancelled" if job.cancel and job.result is None else "done"
            except FaceSwapError as exc:
                job.state, job.error = "error", exc.code
            except Exception as exc:
                log.exception("job %s failed", job.id)
                job.state, job.error, job.detail = "error", "internal", str(exc)
            finally:
                job.finished = time.time()

        with self._lock:
            if exclusive and self.busy():
                return None
            self._jobs[job.id] = job
            self._prune()
        threading.Thread(target=run, name=f"faceswap-job-{job.kind}", daemon=True).start()
        return job

    def _prune(self) -> None:
        finished = [j for j in self._jobs.values() if j.state != "running"]
        for job in sorted(finished, key=lambda j: j.started)[: max(0, len(self._jobs) - self._keep)]:
            self._jobs.pop(job.id, None)
