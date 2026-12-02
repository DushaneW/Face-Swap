from __future__ import annotations

import uuid
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Depends, File, Query, UploadFile

from faceswap.core.errors import BlockedContentError, ImageTooLargeError, NoFaceError, VideoError
from faceswap.media import VIDEO_EXTENSIONS, decode_image, jpeg_data_url, probe, read_frame_at
from faceswap.models import REQUIRED
from faceswap.server.context import ApiError, AppContext, ctx, safe_name, session
from faceswap.server.schemas import DetectIn, ReferenceIn
from faceswap.server.state import Session, SourceEntry

router = APIRouter(prefix="/api", tags=["media"])
MAX_SOURCES = 10


def _faces_payload(c: AppContext, frame, faces) -> list[dict[str, Any]]:
    h, w = frame.shape[:2]
    out = []
    for i, f in enumerate(faces):
        x1, y1, x2, y2 = (float(v) for v in f.bbox)
        x1, y1, x2, y2 = max(x1, 0), max(y1, 0), min(x2, w), min(y2, h)
        out.append(
            {
                "index": i,
                "box": [x1 / w, y1 / h, (x2 - x1) / w, (y2 - y1) / h],
                "score": round(f.score, 3),
                "thumb": jpeg_data_url(c.engine.thumbnail(frame, f, 128), 80),
            }
        )
    return out


def _detect(c: AppContext, frame, threshold: float, size: int = 640):
    c.engine.store.ensure("scrfd_2.5g")
    return c.engine.detect(frame, threshold, size)


DetSize = Query(640, ge=320, le=1600, multiple_of=32)


def _read(up: UploadFile, c: AppContext) -> bytes:
    limit = c.config.max_upload_mb << 20
    data = up.file.read(limit + 1)
    if len(data) > limit:
        raise ApiError("too_large", 413)
    return data


@router.post("/sources")
def add_sources(files: list[UploadFile] = File(...), c: AppContext = Depends(ctx), s: Session = Depends(session)):
    can_analyse = not c.engine.store.missing(["scrfd_2.5g", "arcface_w600k_r50", "open_nsfw"])
    for up in files[: max(0, MAX_SOURCES - len(s.sources))]:
        data = _read(up, c)
        sid = uuid.uuid4().hex[:10]
        entry = SourceEntry(sid, up.filename or "image", len(data), "unreadable")
        try:
            frame = decode_image(data)
        except ImageTooLargeError:
            entry.status, frame = "too_large", None
        if frame is not None:
            path = s.dir / f"src_{sid}_{safe_name(up.filename)}"
            path.write_bytes(data)
            entry.w, entry.h = frame.shape[1], frame.shape[0]
            entry.url = s.add_file(path)
            entry.preview = jpeg_data_url(frame, 80, 240)
            if not can_analyse:
                entry.status = "models_missing"
            else:
                try:
                    entry.identity = c.engine.build_identity([frame])
                    entry.status, entry.thumb = "ok", jpeg_data_url(entry.identity.faces[0], 85)
                except NoFaceError:
                    entry.status = "no_face"
                except BlockedContentError:
                    entry.status, entry.preview = "blocked", None
        s.sources[sid] = entry
    s.rebuild_identity()
    return s.public()


@router.delete("/sources/{sid}")
def remove_source(sid: str, s: Session = Depends(session)):
    s.sources.pop(sid, None)
    s.rebuild_identity()
    return s.public()


@router.delete("/sources")
def clear_sources(s: Session = Depends(session)):
    s.sources.clear()
    s.rebuild_identity()
    return s.public()


@router.post("/photo")
def set_photo(
    file: UploadFile = File(...),
    threshold: float = 0.5,
    size: int = DetSize,
    c: AppContext = Depends(ctx),
    s: Session = Depends(session),
):
    data = _read(file, c)
    frame = decode_image(data)
    if frame is None:
        raise ApiError("unreadable")
    path = s.dir / f"photo_{uuid.uuid4().hex[:8]}_{safe_name(file.filename)}"
    path.write_bytes(data)
    faces = _detect(c, frame, threshold, size)
    s.photo = {
        "name": file.filename or "image",
        "size": len(data),
        "w": frame.shape[1],
        "h": frame.shape[0],
        "url": s.add_file(path),
        "faces": _faces_payload(c, frame, faces),
        "threshold": threshold,
        "det_size": size,
        "frame": frame,
        "path": path,
    }
    return s.public()


@router.post("/photo/detect")
def redetect(body: DetectIn, c: AppContext = Depends(ctx), s: Session = Depends(session)):
    if not s.photo:
        raise ApiError("no_target")
    faces = _detect(c, s.photo["frame"], body.threshold, body.size)
    s.photo.update(faces=_faces_payload(c, s.photo["frame"], faces), threshold=body.threshold, det_size=body.size)
    return s.public()


@router.delete("/photo")
def clear_photo(s: Session = Depends(session)):
    s.photo = None
    return s.public()


@router.post("/video")
def set_video(file: UploadFile = File(...), c: AppContext = Depends(ctx), s: Session = Depends(session)):
    if Path(file.filename or "").suffix.lower() not in VIDEO_EXTENSIONS:
        raise ApiError("unsupported_video")
    limit = c.config.max_upload_mb << 20
    path = s.dir / f"video_{uuid.uuid4().hex[:8]}_{safe_name(file.filename)}"
    size = 0
    with open(path, "wb") as fh:
        while chunk := file.file.read(1 << 20):
            size += len(chunk)
            if size > limit:
                fh.close()
                path.unlink(missing_ok=True)
                raise ApiError("too_large", 413)
            fh.write(chunk)
    try:
        info = probe(path)
        poster = read_frame_at(path, 0)
    except VideoError:
        path.unlink(missing_ok=True)
        raise ApiError("unreadable") from None
    s.video = {
        "name": file.filename or "video",
        "size": size,
        "w": info.width,
        "h": info.height,
        "fps": round(info.fps, 3),
        "frames": info.frames,
        "duration": round(info.duration, 3),
        "audio": info.has_audio,
        "codec": info.codec,
        "url": s.add_file(path),
        "poster": jpeg_data_url(poster, 80, 320),
        "path": path,
    }
    s.reference, s.reference_embedding = None, None
    return s.public()


@router.delete("/video")
def clear_video(s: Session = Depends(session)):
    s.video, s.reference, s.reference_embedding = None, None, None
    return s.public()


def _video_frame(s: Session, t: float):
    if not s.video:
        raise ApiError("no_video")
    try:
        return read_frame_at(s.video["path"], t)
    except VideoError:
        raise ApiError("unreadable") from None


@router.get("/video/frame")
def video_frame(
    t: float,
    threshold: float = 0.5,
    size: int = DetSize,
    c: AppContext = Depends(ctx),
    s: Session = Depends(session),
):
    frame = _video_frame(s, t)
    faces = _detect(c, frame, threshold, size)
    return {"t": t, "image": jpeg_data_url(frame, 85, 1280), "faces": _faces_payload(c, frame, faces)}


@router.post("/video/reference")
def set_reference(body: ReferenceIn, c: AppContext = Depends(ctx), s: Session = Depends(session)):
    frame = _video_frame(s, body.t)
    c.engine.store.ensure_all(REQUIRED[:2])
    faces = _detect(c, frame, body.threshold, body.size)
    if body.index >= len(faces):
        raise ApiError("no_reference")
    s.reference_embedding = c.engine.embed(frame, faces[body.index])
    s.reference = {
        "t": body.t,
        "index": body.index,
        "thumb": jpeg_data_url(c.engine.thumbnail(frame, faces[body.index], 128), 85),
    }
    return s.public()


@router.delete("/video/reference")
def clear_reference(s: Session = Depends(session)):
    s.reference, s.reference_embedding = None, None
    return s.public()
