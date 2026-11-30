from __future__ import annotations

import cv2
import numpy as np


def add_label(frame: np.ndarray, text: str = "AI") -> np.ndarray:
    out = frame.copy()
    h, w = out.shape[:2]
    scale = max(0.4, min(w, h) / 900)
    thickness = max(1, int(scale * 2))
    (tw, th), base = cv2.getTextSize(text, cv2.FONT_HERSHEY_SIMPLEX, scale, thickness)
    pad = int(8 * scale)
    x, y = w - tw - 3 * pad, h - 2 * pad
    overlay = out.copy()
    cv2.rectangle(overlay, (x - pad, y - th - pad), (x + tw + pad, y + base + pad // 2), (0, 0, 0), -1)
    out = cv2.addWeighted(overlay, 0.45, out, 0.55, 0)
    cv2.putText(out, text, (x, y), cv2.FONT_HERSHEY_SIMPLEX, scale, (255, 255, 255), thickness, cv2.LINE_AA)
    return out
