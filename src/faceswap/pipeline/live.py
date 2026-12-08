from __future__ import annotations

import time
from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np

from faceswap.face.detector import FaceDetector
from faceswap.face.tracking import FaceTracker
from faceswap.face.types import Face
from faceswap.media.image import decode_image, encode_jpeg
from faceswap.pipeline.engine import Engine, SourceIdentity
from faceswap.pipeline.settings import Settings
from faceswap.processors.masks import FaceParser, MaskBuilder
from faceswap.processors.swapper import FaceSwapper


@dataclass
class LiveFrame:
    jpeg: bytes
    faces: int
    ms: float


class ReusedParser:
    """Face parser that recomputes its mask only every few frames.

    The swap crop is aligned to the face, so the mask barely changes between frames: refreshing it
    every 3rd frame saves ~18 ms per frame at a mean mask difference under 1%.
    """

    def __init__(self, parser: FaceParser, every: int = 3):
        self.parser = parser
        self.every = every
        self._mask: np.ndarray | None = None
        self._key: tuple = ()
        self._age = 0

    def reset(self) -> None:
        self._mask = None

    def __call__(self, crop: np.ndarray, regions: Sequence[str]) -> np.ndarray:
        key = (crop.shape, tuple(regions))
        if self._mask is None or self._age >= self.every or key != self._key:
            self._mask, self._key, self._age = self.parser(crop, regions), key, 0
        self._age += 1
        return self._mask


class LiveSession:
    DETECTOR_SIZE = 320  # webcam faces are big; 3x cheaper than 640 with the same hits
    SAFETY_EVERY = 60
    HOLD_SECONDS = 0.3

    def __init__(self, engine: Engine):
        self.engine = engine
        self.detector = FaceDetector(engine.pool, self.DETECTOR_SIZE)
        self.tracker = FaceTracker(strength=0.5, beta=0.04)
        masks = MaskBuilder(engine.pool)
        self.parser = masks.parser = ReusedParser(masks.parser)  # type: ignore[assignment]
        self.swapper = FaceSwapper(engine.pool, masks)
        self.settings = self.configure({})
        self._count = 0
        self._track: int | None = None
        self._latent: tuple[int, np.ndarray] | None = None
        self._held: tuple[Face, float] | None = None

    @staticmethod
    def configure(data: dict) -> Settings:
        # 512 px and the restoration models are far too slow for a camera feed
        boost = 2 if str(data.get("boost")) == "2" else 1
        return Settings.from_dict(data, target_mode="largest", boost=boost, enhancer=None)

    def update_settings(self, data: dict) -> None:
        self.settings = self.configure(data)
        self.parser.reset()

    def _latent_for(self, identity: SourceIdentity) -> np.ndarray:
        if self._latent is None or self._latent[0] != id(identity):
            self._latent = (id(identity), self.swapper.latent(identity.embedding))
        return self._latent[1]

    def swap(self, frame: np.ndarray, identity: SourceIdentity, t: float) -> tuple[np.ndarray, int]:
        """Swap the largest face of one camera frame. `t` is the frame time in seconds."""
        s = self.settings
        faces = self.tracker(self.detector.detect(frame, s.det_threshold), t)
        if faces:
            face = max(faces, key=lambda f: f.area)
            self._held = (face.copy(), t)
        elif self._held and t - self._held[1] <= self.HOLD_SECONDS:
            # motion blur makes the detector miss single frames; without this the real face flashes through
            face = self._held[0]
        else:
            return frame, 0
        if face.track_id != self._track:  # someone else in front of the camera
            self._track = face.track_id
            self.parser.reset()
        out = self.swapper.swap(
            frame,
            face,
            self._latent_for(identity),
            boost=s.boost,
            occlusion=s.occlusion,
            regions=s.mask_regions(),
            color_fix=s.color_fix,
            mask_blur=s.mask_blur,
        )
        return out, 1

    def step(self, frame: np.ndarray, identity: SourceIdentity, t: float) -> tuple[np.ndarray, int]:
        """`swap` plus the periodic content check; a flagged frame comes back black."""
        self._count += 1
        if self._count % self.SAFETY_EVERY == 1 and self.engine.filter.is_explicit(frame):
            return np.zeros_like(frame), 0
        return self.swap(frame, identity, t)

    def process(self, jpeg: bytes, identity: SourceIdentity) -> LiveFrame | None:
        t0 = time.perf_counter()
        frame = decode_image(jpeg)
        if frame is None:
            return None
        out, n = self.step(frame, identity, t0)
        return LiveFrame(encode_jpeg(out, 88), n, (time.perf_counter() - t0) * 1000)
