from __future__ import annotations

from fastapi import APIRouter, Depends

from faceswap import __version__
from faceswap.models import MODELS, available_devices
from faceswap.pipeline.settings import PRESETS
from faceswap.server.context import ApiError, AppContext, ctx, session
from faceswap.server.schemas import ConsentIn, DeviceIn
from faceswap.server.state import Session

router = APIRouter(prefix="/api", tags=["status"])


@router.get("/status")
def status(c: AppContext = Depends(ctx), s: Session = Depends(session)) -> dict:
    store = c.engine.store
    downloading = c.jobs.running("models")
    return {
        "version": __version__,
        "lang": c.config.lang,
        "device": c.engine.pool.device,
        "devices": available_devices(),
        "gpu": c.gpu,
        "busy": c.jobs.busy(),
        "models": [
            {
                "key": k,
                "name": m.filename,
                "purpose": m.purpose,
                "size_mb": m.size_mb,
                "required": m.required,
                "license": m.license,
                "ready": store.is_present(k),
            }
            for k, m in MODELS.items()
        ],
        "downloading": downloading.id if downloading else None,
        "presets": {name: values for name, values in PRESETS.items() if name != "live"},
        "session": s.public(),
    }


@router.get("/health")
def health() -> dict:
    return {"ok": True, "version": __version__}


@router.post("/device")
def set_device(body: DeviceIn, c: AppContext = Depends(ctx)) -> dict:
    if body.device not in available_devices():
        raise ApiError("bad_device")
    if c.jobs.busy():
        raise ApiError("busy", 409)
    c.engine.pool.set_device(body.device)
    return {"device": c.engine.pool.device}


@router.post("/consent")
def consent(body: ConsentIn, s: Session = Depends(session)) -> dict:
    s.consent = body.accepted
    return {"consent": s.consent}
