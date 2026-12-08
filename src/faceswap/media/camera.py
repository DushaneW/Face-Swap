from __future__ import annotations

import sys
import threading
import time
from pathlib import Path
from typing import Protocol

import cv2
import numpy as np

from faceswap.core.errors import FaceSwapError


class CameraError(FaceSwapError):
    code = "camera"


class FrameSource(Protocol):
    width: int
    height: int
    fps: float

    def read(self) -> tuple[np.ndarray, float] | None:
        """Next frame and its time in seconds, or None when the source has ended."""
        ...

    def close(self) -> None: ...


class CameraSource:
    """A webcam read on its own thread, keeping only the newest frame.

    Reading in the processing loop instead lets frames pile up in the driver
    whenever a swap takes longer than one frame interval, and the delay grows
    by that backlog. Dropping here keeps it at one frame.
    """

    def __init__(self, index: int = 0, width: int = 1280, height: int = 720, fps: float = 30):
        # Media Foundation takes seconds to open a camera and often ignores the requested size
        api = cv2.CAP_DSHOW if sys.platform == "win32" else cv2.CAP_ANY
        cap = cv2.VideoCapture(index, api)
        if not cap.isOpened():
            raise CameraError(f"cannot open camera {index}")
        cap.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter.fourcc(*"MJPG"))  # raw YUY2 tops out at 5-10 fps in 720p
        cap.set(cv2.CAP_PROP_FRAME_WIDTH, width)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, height)
        cap.set(cv2.CAP_PROP_FPS, fps)
        cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
        ok, frame = cap.read()
        if not ok:
            cap.release()
            raise CameraError(f"camera {index} opened but returned no frame (in use by another app?)")
        self._cap = cap
        self.height, self.width = frame.shape[:2]
        self.fps = cap.get(cv2.CAP_PROP_FPS) or fps
        self._frame: tuple[np.ndarray, float] | None = (frame, time.perf_counter())
        self._last: float | None = None
        self._fresh = threading.Condition()
        self._running = True
        self._thread = threading.Thread(target=self._grab, name="camera", daemon=True)
        self._thread.start()

    def _grab(self) -> None:
        while self._running:
            ok, frame = self._cap.read()
            with self._fresh:
                self._frame = (frame, time.perf_counter()) if ok else None
                self._fresh.notify()
            if not ok:
                return

    def read(self) -> tuple[np.ndarray, float] | None:
        with self._fresh:
            # wait for a frame we have not handed out yet
            self._fresh.wait_for(lambda: self._frame is None or self._frame[1] != self._last, 2.0)
            item = self._frame
            if item is not None:
                self._last = item[1]
            return item

    def close(self) -> None:
        self._running = False
        self._thread.join(timeout=2)
        self._cap.release()


class FileSource:
    """A video file read frame by frame, as a stand-in camera.

    Nothing is dropped and the frame times come from the file's own rate, so a
    run is reproducible regardless of how fast the machine swaps.
    """

    def __init__(self, path: str | Path, loop: bool = False):
        self._cap = cv2.VideoCapture(str(path))
        if not self._cap.isOpened():
            raise CameraError(f"cannot open {path}")
        self.width = int(self._cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        self.height = int(self._cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        self.fps = self._cap.get(cv2.CAP_PROP_FPS) or 30.0
        self.loop = loop
        self._index = 0

    def read(self) -> tuple[np.ndarray, float] | None:
        ok, frame = self._cap.read()
        if not ok and self.loop and self._index:
            self._cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
            ok, frame = self._cap.read()
        if not ok:
            return None
        t = self._index / self.fps
        self._index += 1
        return frame, t

    def close(self) -> None:
        self._cap.release()


def open_source(spec: str, width: int = 1280, height: int = 720, loop: bool = False) -> FrameSource:
    """`spec` is a camera index ("0") or the path of a video file."""
    if spec.isdigit():
        return CameraSource(int(spec), width, height)
    if not Path(spec).is_file():
        raise CameraError(f"no camera index or video file '{spec}'")
    return FileSource(spec, loop)
