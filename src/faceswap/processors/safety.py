from __future__ import annotations

import cv2
import numpy as np

from faceswap.core.errors import BlockedContentError
from faceswap.models.runtime import SessionPool

_MEAN = np.array([104, 117, 123], np.float32)


class ContentFilter:
    MODEL = "open_nsfw"
    THRESHOLD = 0.8

    def __init__(self, pool: SessionPool):
        self.pool = pool

    def score(self, frame: np.ndarray) -> float:
        session = self.pool.get(self.MODEL)
        x = cv2.resize(frame, (224, 224)).astype(np.float32) - _MEAN
        return float(session.run(None, {session.get_inputs()[0].name: x[None]})[0][0][1])

    def is_explicit(self, frame: np.ndarray) -> bool:
        return self.score(frame) > self.THRESHOLD

    def check(self, frame: np.ndarray) -> None:
        if self.is_explicit(frame):
            raise BlockedContentError()
