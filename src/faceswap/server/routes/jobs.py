from __future__ import annotations

import time
import uuid
from collections.abc import Callable
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Response

from faceswap.media import encode_jpeg, write_image
from faceswap.models import MODELS, REQUIRED
from faceswap.pipeline import Settings
from faceswap.pipeline.video import Progress
from faceswap.server.context import ApiError, AppContext, ctx, require_ready, safe_name, session
from faceswap.server.schemas import ModelsJobIn, PhotoJobIn, VideoJobIn
from faceswap.server.state import Job, Session

router = APIRouter(prefix="/api/jobs", tags=["jobs"])


def _settings(data: dict, **override) -> Settings:
    try:
        return Settings.from_dict(data, **override)
    except (ValueError, TypeError):
        raise ApiError("bad_settings") from None


def _ensure_models(c: AppContext, keys: list[str], job: Job) -> None:
    missing = c.engine.store.missing(keys)
    for n, key in enumerate(missing):
        job.stage, job.detail = "models", MODELS[key].filename

        def progress(frac: float, _text: str, n: int = n) -> None:
            job.progress = (n + frac) / len(missing)

        c.engine.store.ensure(key, progress)
    job.progress = 0.0


def _start(c: AppContext, job: Job, work: Callable[[Job], None], *, exclusive: bool = True) -> dict:
    started = c.jobs.start(job, work, exclusive=exclusive)
    if started is None:
        raise ApiError("busy", 409)
    return started.public()


@router.post("/photo")
def photo(body: PhotoJobIn, c: AppContext = Depends(ctx), s: Session = Depends(session)) -> dict:
    require_ready(c, s)
    if not s.photo:
        raise ApiError("no_target")
    if not body.selected:
        raise ApiError("no_selection")
    settings = _settings(
        body.settings,
        target_mode="selected",
        selected=tuple(body.selected),
        det_threshold=s.photo.get("threshold", 0.5),
        det_size=s.photo.get("det_size", 640),
    )
    photo_, identity = s.photo, s.identity
    assert identity is not None

    def work(job: Job) -> None:
        _ensure_models(c, settings.required_models(), job)
        job.stage, job.progress = "processing", 0.3
        t0 = time.perf_counter()
        out, n = c.engine.swap_image(photo_["frame"], identity, settings)
        ms = (time.perf_counter() - t0) * 1000
        job.stage, job.progress = "encoding", 0.9
        path = write_image(out, s.dir / f"result_{uuid.uuid4().hex[:8]}.png")
        job.result = {
            "url": s.add_file(path),
            "w": out.shape[1],
            "h": out.shape[0],
            "faces": n,
            "ms": round(ms),
            "filename": f"{safe_name(Path(photo_['name']).stem)}_faceswap.png",
            "bytes": path.stat().st_size,
            "of": photo_["url"],
        }
        s.photo_result = job.result
        job.progress = 1.0

    return _start(c, Job("photo"), work)


@router.post("/video")
def video(body: VideoJobIn, c: AppContext = Depends(ctx), s: Session = Depends(session)) -> dict:
    require_ready(c, s)
    if not s.video:
        raise ApiError("no_video")
    if body.mode == "reference" and s.reference_embedding is None:
        raise ApiError("no_reference")
    settings = _settings(body.settings, target_mode=body.mode)
    video_, identity, reference = s.video, s.identity, s.reference_embedding if body.mode == "reference" else None
    assert identity is not None

    def work(job: Job) -> None:
        _ensure_models(c, settings.required_models(), job)
        job.stage = "processing"

        def progress(p: Progress) -> None:
            job.progress = p.fraction
            job.detail = f"{p.fps:.1f}"
            if p.preview is not None:
                job.set_preview(encode_jpeg(p.preview, 80))
            if job.cancel:
                job.stage = "encoding"

        out = s.dir / f"result_{uuid.uuid4().hex[:8]}.mp4"
        result = c.renderer.render(
            video_["path"],
            out,
            identity,
            settings,
            reference=reference,
            start=body.start,
            max_seconds=body.max_seconds or None,
            on_progress=progress,
            should_stop=lambda: job.cancel,
        )
        job.stage = "encoding"
        job.result = {
            "url": s.add_file(result.path),
            "bytes": result.path.stat().st_size,
            "frames": result.frames,
            "filename": f"{safe_name(Path(video_['name']).stem)}_faceswap.mp4",
            "encoder": result.encoder,
            "partial": result.partial,
            "of": video_["url"],
        }
        s.video_result = job.result

    return _start(c, Job("video"), work)


@router.post("/models")
def models(body: ModelsJobIn, c: AppContext = Depends(ctx)) -> dict:
    running = c.jobs.running("models")
    if running:
        return running.public()
    if body.scope == "required":
        keys = list(REQUIRED)
    elif body.scope == "all":
        keys = list(MODELS)
    elif body.scope in MODELS:
        keys = [body.scope]
    else:
        raise ApiError("unknown_model")

    def work(job: Job) -> None:
        _ensure_models(c, keys, job)
        job.progress = 1.0

    return _start(c, Job("models"), work, exclusive=False)


@router.get("/{jid}")
def status(jid: str, c: AppContext = Depends(ctx)) -> dict:
    job = c.jobs.get(jid)
    if not job:
        raise ApiError("not_found", 404)
    return job.public()


@router.get("/{jid}/preview")
def preview(jid: str, c: AppContext = Depends(ctx)) -> Response:
    job = c.jobs.get(jid)
    if not job or not job.preview:
        raise HTTPException(404)
    return Response(job.preview, media_type="image/jpeg", headers={"Cache-Control": "no-store"})


@router.post("/{jid}/cancel")
def cancel(jid: str, c: AppContext = Depends(ctx)) -> dict:
    job = c.jobs.get(jid)
    if job:
        job.cancel = True
    return {"ok": True}
