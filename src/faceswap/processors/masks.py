from __future__ import annotations

from collections.abc import Sequence

import cv2
import numpy as np

from faceswap.face.alignment import box_mask
from faceswap.models.runtime import SessionPool

# BiSeNet (CelebAMask-HQ) labels
PARSER_REGIONS: dict[str, int] = {
    "skin": 1,
    "left-eyebrow": 2,
    "right-eyebrow": 3,
    "left-eye": 4,
    "right-eye": 5,
    "glasses": 6,
    "nose": 10,
    "mouth": 11,
    "upper-lip": 12,
    "lower-lip": 13,
}
DEFAULT_REGIONS: tuple[str, ...] = tuple(PARSER_REGIONS)

_MEAN = np.array([0.485, 0.456, 0.406], np.float32) * 255
_SCALE = 1.0 / (np.array([0.229, 0.224, 0.225], np.float32) * 255)


def _feather(mask: np.ndarray, size: tuple[int, int]) -> np.ndarray:
    mask = cv2.resize(mask.clip(0, 1), size)
    return (cv2.GaussianBlur(mask, (0, 0), 5).clip(0.5, 1) - 0.5) * 2


class FaceParser:
    MODEL = "bisenet_resnet_34"

    def __init__(self, pool: SessionPool):
        self.pool = pool

    def __call__(self, crop: np.ndarray, regions: Sequence[str] = DEFAULT_REGIONS) -> np.ndarray:
        session = self.pool.get(self.MODEL)
        x = cv2.resize(crop, (512, 512))[:, :, ::-1].astype(np.float32)
        x = np.ascontiguousarray(((x - _MEAN) * _SCALE).transpose(2, 0, 1)[None])
        # skip the two auxiliary heads, they triple the device->host copy
        logits = session.run([session.get_outputs()[0].name], {session.get_inputs()[0].name: x})[0][0]
        # output is 512px but we only need crop resolution
        step = max(1, logits.shape[1] // crop.shape[0])
        logits = logits[:, ::step, ::step]
        keep = [PARSER_REGIONS[r] for r in regions]
        other = [i for i in range(logits.shape[0]) if i not in keep]
        # == isin(argmax(0), keep), argmax over axis 0 is very slow in numpy
        mask = (np.max(logits[keep], axis=0) > np.max(logits[other], axis=0)).astype(np.float32)
        return _feather(mask, crop.shape[:2][::-1])


class OcclusionMasker:
    MODEL = "xseg_1"
    SIZE = 256

    def __init__(self, pool: SessionPool):
        self.pool = pool

    def __call__(self, crop: np.ndarray) -> np.ndarray:
        session = self.pool.get(self.MODEL)
        inp = session.get_inputs()[0]
        x = cv2.resize(crop, (self.SIZE, self.SIZE)).astype(np.float32)[None] / 255.0
        if inp.shape[1] == 3:  # NCHW export
            x = x.transpose(0, 3, 1, 2)
        out = np.squeeze(session.run(None, {inp.name: x})[0]).astype(np.float32)
        return _feather(out, crop.shape[:2][::-1])


class MaskBuilder:
    def __init__(self, pool: SessionPool):
        self.parser = FaceParser(pool)
        self.occluder = OcclusionMasker(pool)

    def build(
        self,
        crop: np.ndarray,
        *,
        blur: float = 0.3,
        regions: Sequence[str] | None = DEFAULT_REGIONS,
        occlusion: bool = False,
    ) -> np.ndarray:
        mask = box_mask(crop.shape[0], blur=blur)
        if occlusion:
            mask = np.minimum(mask, self.occluder(crop))
        if regions:
            mask = np.minimum(mask, self.parser(crop, regions))
        return mask
