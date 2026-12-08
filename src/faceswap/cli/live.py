"""`faceswap live`: the webcam swap in a local window, optionally fed to a virtual camera."""

from __future__ import annotations

import time
from collections import deque
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any

import cv2
import numpy as np

from faceswap.core.errors import FaceSwapError
from faceswap.media.camera import FrameSource
from faceswap.pipeline.engine import Engine, SourceIdentity
from faceswap.pipeline.live import LiveSession

WINDOW = "Face Swap"
KEYS = "q/Esc quit   space pause swap   m mirror   s snapshot"


@dataclass
class LiveStats:
    frames: int = 0
    swapped: int = 0
    total_ms: float = 0.0
    recent_ms: float = 0.0  # smoothed, so the warm-up frames fade out of the readout
    _recent: deque[float] = field(default_factory=lambda: deque(maxlen=120))

    def add(self, now: float, ms: float, faces: int) -> None:
        self.recent_ms = ms if not self.frames else 0.9 * self.recent_ms + 0.1 * ms
        self.frames += 1
        self.swapped += faces > 0
        self.total_ms += ms
        self._recent.append(now)

    @property
    def mean_ms(self) -> float:
        return self.total_ms / self.frames if self.frames else 0.0

    def fps(self, now: float) -> float:
        while self._recent and now - self._recent[0] > 1.0:
            self._recent.popleft()
        return float(len(self._recent))


def open_virtual_camera(width: int, height: int, fps: float) -> Any:
    try:
        import pyvirtualcam
    except ImportError:
        raise FaceSwapError(
            'virtual camera needs pyvirtualcam: pip install "faceswap[virtualcam]"', code="camera"
        ) from None
    try:
        return pyvirtualcam.Camera(width, height, fps, fmt=pyvirtualcam.PixelFormat.BGR, print_fps=False)
    except RuntimeError as exc:
        # Windows and macOS need OBS (its virtual camera driver), Linux needs v4l2loopback
        raise FaceSwapError(f"no virtual camera device: {exc}", code="camera") from None


def draw_hud(frame: np.ndarray, text: str) -> np.ndarray:
    font, scale, thick = cv2.FONT_HERSHEY_SIMPLEX, 0.5, 1
    (w, h), base = cv2.getTextSize(text, font, scale, thick)
    x, y = 10, 10 + h
    cv2.rectangle(frame, (x - 6, y - h - 6), (x + w + 6, y + base + 4), (18, 14, 11), cv2.FILLED)
    cv2.putText(frame, text, (x, y), font, scale, (245, 241, 237), thick, cv2.LINE_AA)
    return frame


def snapshot_path(folder: Path, now: datetime | None = None) -> Path:
    return folder / f"faceswap-{(now or datetime.now()):%Y%m%d-%H%M%S}.png"


class LiveLoop:
    def __init__(
        self,
        engine: Engine,
        identity: SourceIdentity,
        source: FrameSource,
        *,
        boost: int = 1,
        mirror: bool = True,
        window: bool = True,
        virtual: Any = None,
        snapshot_dir: Path = Path(),
        log: Callable[[str], None] = print,
    ):
        self.session = LiveSession(engine)
        self.session.update_settings({"boost": boost})
        self.identity = identity
        self.source = source
        self.mirror = mirror
        self.window = window
        self.virtual = virtual
        self.snapshot_dir = snapshot_dir
        self.log = log
        self.paused = False
        self.stats = LiveStats()

    def run(self, max_frames: int | None = None) -> LiveStats:
        if self.window:
            cv2.namedWindow(WINDOW, cv2.WINDOW_NORMAL)
            cv2.resizeWindow(WINDOW, self.source.width, self.source.height)
        try:
            while max_frames is None or self.stats.frames < max_frames:
                item = self.source.read()
                if item is None:
                    break
                out = self._frame(*item)
                if self.window and not self._show(out):
                    break
        finally:
            if self.window:
                cv2.destroyWindow(WINDOW)
        return self.stats

    def _frame(self, frame: np.ndarray, t: float) -> np.ndarray:
        start = time.perf_counter()
        out, faces = (frame, 0) if self.paused else self.session.step(frame, self.identity, t)
        now = time.perf_counter()
        self.stats.add(now, (now - start) * 1000, faces)
        if self.virtual is not None:
            # unmirrored: call apps flip the self view themselves, and text must read right for the others
            self.virtual.send(out)
        return out

    def _show(self, out: np.ndarray) -> bool:
        now = time.perf_counter()
        view = cv2.flip(out, 1) if self.mirror else out.copy()
        hud = f"{self.stats.fps(now):.0f} fps  {self.stats.recent_ms:.0f} ms"
        cv2.imshow(WINDOW, draw_hud(view, hud + ("  paused" if self.paused else "")))
        key = cv2.waitKey(1) & 0xFF
        if key in (ord("q"), 27) or cv2.getWindowProperty(WINDOW, cv2.WND_PROP_VISIBLE) < 1:
            return False
        if key == ord(" "):
            self.paused = not self.paused
        elif key == ord("m"):
            self.mirror = not self.mirror
        elif key == ord("s"):
            path = snapshot_path(self.snapshot_dir)
            cv2.imwrite(str(path), out)
            self.log(f"saved {path}")
        return True
