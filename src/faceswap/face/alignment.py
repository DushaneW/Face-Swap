from __future__ import annotations

import cv2
import numpy as np

ARCFACE_112 = np.array(
    [[38.2946, 51.6963], [73.5318, 51.5014], [56.0252, 71.7366], [41.5493, 92.3655], [70.7299, 92.2041]],
    dtype=np.float32,
)
# inswapper uses the 128px variant
ARCFACE_128 = ARCFACE_112 + np.array([8.0, 0.0], dtype=np.float32)
# 512px FFHQ template used by the restoration models
FFHQ_512 = (
    np.array(
        [
            [0.37691676, 0.46864664],
            [0.62285697, 0.46912813],
            [0.50123859, 0.61331904],
            [0.39308822, 0.72541100],
            [0.61150205, 0.72490465],
        ],
        dtype=np.float32,
    )
    * 512
)


def estimate_affine(kps: np.ndarray, template: np.ndarray) -> np.ndarray:
    matrix, _ = cv2.estimateAffinePartial2D(kps.astype(np.float32), template, method=cv2.LMEDS)
    if matrix is None:
        matrix, _ = cv2.estimateAffinePartial2D(kps.astype(np.float32), template)
    return matrix


def warp_face(frame: np.ndarray, kps: np.ndarray, template: np.ndarray, size: int) -> tuple[np.ndarray, np.ndarray]:
    matrix = estimate_affine(kps, template)
    crop = cv2.warpAffine(frame, matrix, (size, size), borderMode=cv2.BORDER_REPLICATE, flags=cv2.INTER_AREA)
    return crop, matrix


def box_mask(size: int, blur: float = 0.3, padding: tuple[float, float, float, float] = (0, 0, 0, 0)) -> np.ndarray:
    blur_amount = int(size * 0.5 * blur)
    blur_area = max(blur_amount // 2, 1)
    mask: np.ndarray = np.ones((size, size), np.float32)
    t, r, b, l = (int(size * p) for p in padding)
    mask[: max(blur_area, t), :] = 0
    mask[-max(blur_area, b) :, :] = 0
    mask[:, : max(blur_area, l)] = 0
    mask[:, -max(blur_area, r) :] = 0
    if blur_amount > 0:
        mask = cv2.GaussianBlur(mask, (0, 0), blur_amount * 0.25)
    return mask


def paste_back(frame: np.ndarray, crop: np.ndarray, mask: np.ndarray, matrix: np.ndarray) -> np.ndarray:
    h, w = frame.shape[:2]
    inv = cv2.invertAffineTransform(matrix)
    s = crop.shape[0]
    # only blend inside the face's bounding box, not the whole frame
    corners = np.array([[0, 0, 1], [s, 0, 1], [0, s, 1], [s, s, 1]], np.float32) @ inv.T
    x0, y0 = np.floor(corners.min(0)).astype(int) - 2
    x1, y1 = np.ceil(corners.max(0)).astype(int) + 2
    x0, y0, x1, y1 = max(x0, 0), max(y0, 0), min(x1, w), min(y1, h)
    if x1 <= x0 or y1 <= y0:
        return frame

    inv_local = inv.copy()
    inv_local[:, 2] -= (x0, y0)
    size = (x1 - x0, y1 - y0)
    warped_mask = cv2.warpAffine(mask, inv_local, size).clip(0, 1)[..., None]
    warped_crop = cv2.warpAffine(crop, inv_local, size, borderMode=cv2.BORDER_REPLICATE)

    out = frame.copy()
    region = out[y0:y1, x0:x1].astype(np.float32)
    region = warped_mask * warped_crop.astype(np.float32) + (1 - warped_mask) * region
    out[y0:y1, x0:x1] = region.clip(0, 255).astype(np.uint8)
    return out
