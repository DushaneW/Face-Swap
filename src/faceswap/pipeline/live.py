from __future__ import annotations

import time
from dataclasses import dataclass

from faceswap.face.detector import FaceDetector
from faceswap.face.tracking import FaceTracker
from faceswap.media.image import decode_image, encode_jpeg
from faceswap.pipeline.engine import Engine, SourceIdentity
from faceswap.pipeline.settings import Settings


@dataclass
class LiveFrame:
    jpeg: bytes
    faces: int
    ms: float


class LiveSession:
    DETECTOR_SIZE = 320  # webcam faces are big; 3x cheaper than 640 with the same hits
    SAFETY_EVERY = 60

    def __init__(self, engine: Engine):
        self.engine = engine
        self.detector = FaceDetector(engine.pool, self.DETECTOR_SIZE)
        self.tracker = FaceTracker(strength=0.5, beta=0.04)
        self.settings = self.configure({})
        self._count = 0

    @staticmethod
    def configure(data: dict) -> Settings:
        return Settings.from_dict(data, target_mode="largest", boost=1, enhancer=None)

    def update_settings(self, data: dict) -> None:
        self.settings = self.configure(data)

    def process(self, jpeg: bytes, identity: SourceIdentity) -> LiveFrame | None:
        t0 = time.perf_counter()
        frame = decode_image(jpeg)
        if frame is None:
            return None
        self._count += 1
        if self._count % self.SAFETY_EVERY == 1 and self.engine.filter.is_explicit(frame):
            out, n = frame * 0, 0
        else:
            faces = self.tracker(self.detector.detect(frame, self.settings.det_threshold), t0)
            out, n = self.engine.swap_frame(frame, identity, self.settings, faces=faces)
        return LiveFrame(encode_jpeg(out, 88), n, (time.perf_counter() - t0) * 1000)
