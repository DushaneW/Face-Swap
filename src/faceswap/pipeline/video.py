from __future__ import annotations

import queue
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from faceswap.core.logging import get_logger
from faceswap.face.tracking import FaceTracker
from faceswap.media.ffmpeg import VideoInfo, VideoWriter, iter_frames, probe
from faceswap.media.watermark import add_label
from faceswap.pipeline.engine import Engine, SourceIdentity
from faceswap.pipeline.settings import Settings

log = get_logger("video")
_END = object()


@dataclass
class Progress:
    done: int
    total: int
    fps: float
    preview: np.ndarray | None = None

    @property
    def fraction(self) -> float:
        return self.done / self.total if self.total else 0.0


@dataclass
class RenderResult:
    path: Path
    frames: int
    elapsed: float
    encoder: str
    partial: bool


class VideoRenderer:
    PREVIEW_EVERY = 10
    SAFETY_EVERY_SECONDS = 2.0

    def __init__(self, engine: Engine):
        self.engine = engine

    def render(
        self,
        source: str | Path,
        output: str | Path,
        identity: SourceIdentity,
        settings: Settings,
        *,
        reference: np.ndarray | None = None,
        start: float = 0.0,
        max_seconds: float | None = None,
        on_progress: Callable[[Progress], None] | None = None,
        should_stop: Callable[[], bool] | None = None,
    ) -> RenderResult:
        info: VideoInfo = probe(source)
        start = min(max(0.0, start), info.duration)
        remaining = max(1, info.frames - round(start * info.fps))
        total = min(remaining, info.frames_for(max_seconds))
        frames_in: queue.Queue = queue.Queue(maxsize=16)
        frames_out: queue.Queue = queue.Queue(maxsize=16)
        errors: list[BaseException] = []
        stop = threading.Event()

        def decode() -> None:
            try:
                for frame in iter_frames(source, info, total, start=start):
                    if stop.is_set():
                        break
                    frames_in.put(frame)
            except BaseException as exc:
                errors.append(exc)
            finally:
                frames_in.put(_END)

        cfg = self.engine.config
        writer = VideoWriter(
            output, info, audio_from=source, audio_start=start, encoder=cfg.video_encoder, quality=cfg.video_quality
        )

        def encode() -> None:
            try:
                while (item := frames_out.get()) is not _END:
                    writer.write(item)
            except BaseException as exc:
                errors.append(exc)
                stop.set()

        threads = [
            threading.Thread(target=decode, name="faceswap-decode", daemon=True),
            threading.Thread(target=encode, name="faceswap-encode", daemon=True),
        ]
        for th in threads:
            th.start()

        tracker = FaceTracker(settings.smoothing)
        safety_every = max(1, int(info.fps * self.SAFETY_EVERY_SECONDS))
        t0 = time.perf_counter()
        done = 0
        partial = False
        failed = False
        try:
            while (frame := frames_in.get()) is not _END:
                if stop.is_set() or (should_stop and should_stop()):
                    partial = True
                    break
                if done % safety_every == 0:
                    self.engine.filter.check(frame)
                with self.engine.lock:
                    faces = tracker(
                        self.engine.detect(frame, settings.det_threshold, settings.det_size), done / info.fps
                    )
                    out, _ = self.engine.swap_frame(frame, identity, settings, reference, faces=faces)
                if settings.watermark:
                    out = add_label(out)
                frames_out.put(out)
                done += 1
                if on_progress:
                    elapsed = time.perf_counter() - t0
                    on_progress(
                        Progress(
                            done,
                            total,
                            done / elapsed if elapsed else 0.0,
                            out if done % self.PREVIEW_EVERY == 1 else None,
                        )
                    )
        except BaseException:
            failed = True
            raise
        finally:
            stop.set()
            while threads[0].is_alive():  # decoder may be blocked on a full queue
                try:
                    frames_in.get_nowait()
                except queue.Empty:
                    threads[0].join(0.05)
            frames_out.put(_END)
            threads[1].join()
            try:
                writer.close()
            except Exception:
                if not failed:
                    raise
                Path(output).unlink(missing_ok=True)
        if errors:
            raise errors[0]
        elapsed = time.perf_counter() - t0
        log.info("rendered %d frames in %.1fs (%.1f fps, %s)", done, elapsed, done / max(elapsed, 1e-6), writer.encoder)
        return RenderResult(Path(output), done, elapsed, writer.encoder, partial)
