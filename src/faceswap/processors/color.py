from __future__ import annotations

import cv2
import numpy as np


def match_color(src: np.ndarray, ref: np.ndarray, mask: np.ndarray, min_pixels: int = 64) -> np.ndarray:
    # Reinhard colour transfer in LAB, restricted to the mask
    m = mask > 0.5
    if int(m.sum()) < min_pixels:
        return src
    s = cv2.cvtColor(src, cv2.COLOR_BGR2LAB).astype(np.float32)
    r = cv2.cvtColor(ref, cv2.COLOR_BGR2LAB).astype(np.float32)
    for c in range(3):
        sv, rv = s[..., c][m], r[..., c][m]
        s[..., c] = (s[..., c] - sv.mean()) * ((rv.std() + 1e-6) / (sv.std() + 1e-6)) + rv.mean()
    return cv2.cvtColor(s.clip(0, 255).astype(np.uint8), cv2.COLOR_LAB2BGR)
