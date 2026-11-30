from __future__ import annotations

import base64
import os
from pathlib import Path

import cv2
import numpy as np

from faceswap import __version__

IMAGE_EXTENSIONS = frozenset({".jpg", ".jpeg", ".png", ".webp", ".bmp", ".tif", ".tiff"})


def decode_image(data: bytes) -> np.ndarray | None:
    return cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR)


def read_image(path: str | os.PathLike[str]) -> np.ndarray | None:
    return cv2.imdecode(np.fromfile(str(path), np.uint8), cv2.IMREAD_COLOR)


def encode_jpeg(img: np.ndarray, quality: int = 85) -> bytes:
    ok, buf = cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, quality])
    if not ok:
        raise ValueError("JPEG encoding failed")
    return buf.tobytes()


def jpeg_data_url(img: np.ndarray, quality: int = 85, max_side: int | None = None) -> str:
    if max_side and max(img.shape[:2]) > max_side:
        s = max_side / max(img.shape[:2])
        img = cv2.resize(img, (int(img.shape[1] * s), int(img.shape[0] * s)), interpolation=cv2.INTER_AREA)
    return "data:image/jpeg;base64," + base64.b64encode(encode_jpeg(img, quality)).decode()


def write_image(img: np.ndarray, path: str | os.PathLike[str]) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.suffix.lower() == ".png":
        from PIL import Image, PngImagePlugin

        meta = PngImagePlugin.PngInfo()
        meta.add_text("Software", f"Face Swap {__version__}")
        meta.add_text("Description", "AI-generated face swap")
        Image.fromarray(cv2.cvtColor(img, cv2.COLOR_BGR2RGB)).save(path, pnginfo=meta)
    else:
        ok, buf = cv2.imencode(path.suffix or ".png", img, [cv2.IMWRITE_JPEG_QUALITY, 95])
        if not ok:
            raise ValueError(f"cannot encode {path.suffix}")
        buf.tofile(str(path))
    return path


def thumbnail(frame: np.ndarray, bbox: np.ndarray, size: int = 160, pad: float = 0.25) -> np.ndarray:
    x1, y1, x2, y2 = bbox
    margin = pad * max(x2 - x1, y2 - y1)
    h, w = frame.shape[:2]
    x1, y1 = int(max(0, x1 - margin)), int(max(0, y1 - margin))
    x2, y2 = int(min(w, x2 + margin)), int(min(h, y2 + margin))
    crop = frame[y1:y2, x1:x2]
    if crop.size == 0:
        return np.zeros((size, size, 3), np.uint8)
    s = size / max(crop.shape[:2])
    return cv2.resize(
        crop, (max(1, int(crop.shape[1] * s)), max(1, int(crop.shape[0] * s))), interpolation=cv2.INTER_AREA
    )
