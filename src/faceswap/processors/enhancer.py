from __future__ import annotations

from collections.abc import Sequence

import cv2
import numpy as np

from faceswap.face.alignment import FFHQ_512, box_mask, paste_back, warp_face
from faceswap.face.types import Face
from faceswap.models.registry import ENHANCER_MODELS
from faceswap.models.runtime import SessionPool
from faceswap.processors.masks import DEFAULT_REGIONS, FaceParser


class FaceEnhancer:
    SIZE = 512

    def __init__(self, pool: SessionPool, parser: FaceParser | None = None):
        self.pool = pool
        self.parser = parser

    def enhance(
        self,
        frame: np.ndarray,
        face: Face,
        model: str = "gfpgan",
        strength: float = 0.8,
        fidelity: float = 0.7,
        regions: Sequence[str] | None = DEFAULT_REGIONS,
    ) -> np.ndarray:
        if model not in ENHANCER_MODELS:
            raise ValueError(f"unknown enhancer '{model}'")
        session = self.pool.get(ENHANCER_MODELS[model])
        crop, matrix = warp_face(frame, face.kps, FFHQ_512, self.SIZE)
        x = (crop[:, :, ::-1].astype(np.float32) / 127.5 - 1.0).transpose(2, 0, 1)[None]

        feed: dict[str, np.ndarray] = {}
        for inp in session.get_inputs():
            if len(inp.shape) == 4:
                feed[inp.name] = x.astype(np.float16 if "float16" in inp.type else np.float32)
            else:  # CodeFormer fidelity
                feed[inp.name] = np.array([fidelity], dtype=np.float64)
        y = session.run(None, feed)[0][0].astype(np.float32)
        y = ((y.clip(-1, 1) + 1) * 127.5).transpose(1, 2, 0)[:, :, ::-1].round().clip(0, 255).astype(np.uint8)
        y = cv2.addWeighted(crop, 1 - strength, y, strength, 0)
        mask = box_mask(self.SIZE, blur=0.3)
        if self.parser and regions:
            # the restorers redraw hair and background too; only keep their output on the face
            mask = np.minimum(mask, self.parser(crop, regions))
        return paste_back(frame, y, mask, matrix)
