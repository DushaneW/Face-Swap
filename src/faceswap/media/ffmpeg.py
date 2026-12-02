from __future__ import annotations

import functools
import json
import shutil
import subprocess
import sys
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np

from faceswap.core.errors import VideoError
from faceswap.core.logging import get_logger

log = get_logger("ffmpeg")
VIDEO_EXTENSIONS = frozenset({".mp4", ".mov", ".mkv", ".avi", ".webm", ".m4v"})
if sys.platform == "win32":  # keep ffmpeg from flashing a console window
    _NO_WINDOW = subprocess.CREATE_NO_WINDOW
else:
    _NO_WINDOW = 0


@functools.cache
def ffmpeg_path() -> str | None:
    exe = shutil.which("ffmpeg")
    if exe:
        return exe
    try:
        import imageio_ffmpeg

        return str(imageio_ffmpeg.get_ffmpeg_exe())
    except Exception:
        return None


@functools.cache
def ffprobe_path() -> str | None:
    exe = shutil.which("ffprobe")
    if exe:
        return exe
    ff = ffmpeg_path()
    if ff:
        candidate = Path(ff).with_name(Path(ff).name.replace("ffmpeg", "ffprobe"))
        if candidate.is_file():
            return str(candidate)
    return None


@dataclass(frozen=True)
class VideoInfo:
    width: int
    height: int
    fps: float
    frames: int
    duration: float
    has_audio: bool
    codec: str = ""

    def frames_for(self, seconds: float | None) -> int:
        return self.frames if not seconds else min(self.frames, max(1, round(seconds * self.fps)))


def probe(path: str | Path) -> VideoInfo:
    probe_exe = ffprobe_path()
    if probe_exe:
        cmd = [probe_exe, "-v", "error", "-show_streams", "-show_format", "-of", "json", str(path)]
        res = subprocess.run(cmd, capture_output=True, text=True, creationflags=_NO_WINDOW)
        if res.returncode == 0:
            data = json.loads(res.stdout)
            video = next((s for s in data.get("streams", []) if s.get("codec_type") == "video"), None)
            if video:
                num, den = (video.get("avg_frame_rate") or video.get("r_frame_rate") or "25/1").split("/")
                fps = float(num) / float(den) if float(den) else 25.0
                w, h = int(video["width"]), int(video["height"])
                rotation = int(
                    next(
                        (sd.get("rotation", 0) for sd in video.get("side_data_list", []) if "rotation" in sd),
                        video.get("tags", {}).get("rotate", 0),
                    )
                )
                if abs(rotation) % 180 == 90:  # decoded frames come out rotated
                    w, h = h, w
                duration = float(video.get("duration") or data.get("format", {}).get("duration") or 0)
                frames = int(video.get("nb_frames") or 0) or round(duration * fps)
                audio = any(s.get("codec_type") == "audio" for s in data["streams"])
                return VideoInfo(w, h, fps, frames, duration or frames / fps, audio, video.get("codec_name", ""))
    cap = cv2.VideoCapture(str(path))
    if not cap.isOpened():
        raise VideoError(f"cannot open {path}")
    fps = cap.get(cv2.CAP_PROP_FPS) or 25.0
    frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    info = VideoInfo(
        int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)),
        int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT)),
        fps,
        frames,
        frames / fps if fps else 0.0,
        False,
    )
    cap.release()
    return info


def read_frame_at(path: str | Path, seconds: float) -> np.ndarray:
    cap = cv2.VideoCapture(str(path))
    cap.set(cv2.CAP_PROP_POS_MSEC, max(0.0, seconds) * 1000)
    ok, frame = cap.read()
    cap.release()
    if not ok:
        raise VideoError(f"no frame at {seconds:.2f}s")
    return frame


def iter_frames(
    path: str | Path, info: VideoInfo, limit: int | None = None, start: float = 0.0
) -> Iterator[np.ndarray]:
    limit = limit or info.frames or None
    exe = ffmpeg_path()
    if not exe:
        cap = cv2.VideoCapture(str(path))
        if start:
            cap.set(cv2.CAP_PROP_POS_MSEC, start * 1000)
        n = 0
        while limit is None or n < limit:
            ok, frame = cap.read()
            if not ok:
                break
            n += 1
            yield frame
        cap.release()
        return

    cmd = [exe, "-v", "error", "-nostdin"]
    if start:
        cmd += ["-ss", f"{start:.3f}"]
    cmd += ["-i", str(path)]
    if limit:
        cmd += ["-frames:v", str(limit)]
    # -vsync is gone since FFmpeg 7
    cmd += ["-f", "rawvideo", "-pix_fmt", "bgr24", "-fps_mode", "passthrough", "-"]
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, creationflags=_NO_WINDOW)
    size = info.width * info.height * 3
    count = 0
    try:
        assert proc.stdout is not None
        assert proc.stderr is not None
        while True:
            buf = proc.stdout.read(size)
            if len(buf) < size:
                break
            count += 1
            yield np.frombuffer(buf, np.uint8).reshape(info.height, info.width, 3)
        if count == 0 and proc.wait() != 0:
            raise VideoError(f"decoding failed: {proc.stderr.read().decode(errors='replace').strip()[-500:]}")
    finally:
        proc.kill()
        proc.wait()


SOFTWARE_ENCODERS = ("libx264", "libx265", "libvpx-vp9")
HARDWARE_ENCODERS = ("h264_nvenc", "hevc_nvenc", "h264_amf", "hevc_amf", "h264_qsv", "hevc_qsv", "h264_videotoolbox")


@functools.cache
def usable_encoders() -> tuple[str, ...]:
    # listed encoders can still fail (no GPU, old driver), so test each one
    exe = ffmpeg_path()
    if not exe:
        return ()
    listed = subprocess.run(
        [exe, "-hide_banner", "-encoders"], capture_output=True, text=True, creationflags=_NO_WINDOW
    ).stdout
    found = []
    for enc in (*HARDWARE_ENCODERS, *SOFTWARE_ENCODERS):
        if f" {enc} " not in listed:
            continue
        test = [
            exe,
            "-v",
            "error",
            "-f",
            "lavfi",
            "-i",
            "color=c=black:s=256x256:d=0.1",
            "-frames:v",
            "2",
            "-c:v",
            enc,
            "-f",
            "null",
            "-",
        ]
        if subprocess.run(test, capture_output=True, creationflags=_NO_WINDOW, timeout=20).returncode == 0:
            found.append(enc)
    return tuple(found)


def pick_encoder(preference: str = "auto") -> str:
    encoders = usable_encoders()
    if preference != "auto":
        if preference in encoders:
            return preference
        log.warning("encoder %s not usable here, falling back to auto", preference)
    for enc in ("h264_nvenc", "h264_amf", "h264_qsv", "h264_videotoolbox", "libx264"):
        if enc in encoders:
            return enc
    return "libx264"


def _quality_args(encoder: str, quality: int) -> list[str]:
    if encoder.endswith("_nvenc"):
        return ["-preset", "p5", "-tune", "hq", "-rc", "vbr", "-cq", str(quality), "-b:v", "0"]
    if encoder.endswith("_amf"):
        return ["-quality", "quality", "-rc", "cqp", "-qp_i", str(quality), "-qp_p", str(quality)]
    if encoder.endswith("_qsv"):
        return ["-global_quality", str(quality)]
    if encoder.endswith("_videotoolbox"):
        return ["-q:v", str(max(1, 100 - quality * 2))]
    if encoder == "libvpx-vp9":
        return ["-crf", str(quality + 12), "-b:v", "0"]
    return ["-preset", "medium", "-crf", str(quality)]


class VideoWriter:
    def __init__(
        self,
        out: str | Path,
        info: VideoInfo,
        *,
        audio_from: str | Path | None = None,
        audio_start: float = 0.0,
        encoder: str = "auto",
        quality: int = 18,
        comment: str = "AI-generated with Face Swap",
    ):
        self.out = Path(out)
        self.out.parent.mkdir(parents=True, exist_ok=True)
        self.info = info
        exe = ffmpeg_path()
        self._cv_writer: cv2.VideoWriter | None = None
        self.encoder = "mp4v"
        if not exe:
            log.warning("ffmpeg not found: writing mp4v without audio")
            self._cv_writer = cv2.VideoWriter(
                str(self.out), cv2.VideoWriter.fourcc(*"mp4v"), info.fps, (info.width, info.height)
            )
            self._proc = None
            return
        self.encoder = pick_encoder(encoder)
        cmd = [
            exe,
            "-y",
            "-v",
            "error",
            "-f",
            "rawvideo",
            "-pix_fmt",
            "bgr24",
            "-s",
            f"{info.width}x{info.height}",
            "-r",
            f"{info.fps:.6f}",
            "-i",
            "-",
        ]
        if audio_from and info.has_audio:
            if audio_start:
                cmd += ["-ss", f"{audio_start:.3f}"]
            cmd += [
                "-i",
                str(audio_from),
                "-map",
                "0:v:0",
                "-map",
                "1:a:0?",
                "-c:a",
                "aac",
                "-b:a",
                "192k",
                "-shortest",
            ]
        if info.width % 2 or info.height % 2:  # yuv420p needs even dimensions
            cmd += ["-vf", "pad=ceil(iw/2)*2:ceil(ih/2)*2"]
        cmd += [
            "-c:v",
            self.encoder,
            *_quality_args(self.encoder, quality),
            "-pix_fmt",
            "yuv420p",
            "-movflags",
            "+faststart",
            "-metadata",
            f"comment={comment}",
            str(self.out),
        ]
        log.debug("encode: %s", " ".join(cmd))
        self._proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=subprocess.PIPE, creationflags=_NO_WINDOW)

    def write(self, frame: np.ndarray) -> None:
        if self._cv_writer is not None:
            self._cv_writer.write(frame)
            return
        assert self._proc is not None
        assert self._proc.stdin is not None
        try:
            self._proc.stdin.write(np.ascontiguousarray(frame).tobytes())
        except BrokenPipeError as exc:
            raise VideoError(f"encoder exited: {self._stderr()}") from exc

    def _stderr(self) -> str:
        if self._proc and self._proc.stderr:
            return self._proc.stderr.read().decode(errors="replace").strip()[-500:]
        return ""

    def close(self) -> None:
        if self._cv_writer is not None:
            self._cv_writer.release()
            return
        if self._proc is None:
            return
        assert self._proc.stdin is not None
        self._proc.stdin.close()
        if self._proc.wait() != 0:
            raise VideoError(f"encoding failed: {self._stderr()}")

    def __enter__(self) -> VideoWriter:
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()


def to_gif(video: str | Path, out: str | Path, *, fps: int = 12, width: int | None = 720) -> Path:
    """Convert a video to a looping GIF with a per-clip palette."""
    exe = ffmpeg_path()
    if not exe:
        raise VideoError("ffmpeg is required to write GIFs")
    scale = f",scale={width}:-2:flags=lanczos" if width else ""
    graph = (
        f"fps={fps}{scale},split[a][b];[a]palettegen=max_colors=128:stats_mode=diff[p];"
        "[b][p]paletteuse=dither=bayer:bayer_scale=4:diff_mode=rectangle"
    )
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    cmd = [exe, "-v", "error", "-y", "-i", str(video), "-filter_complex", graph, "-loop", "0", str(out)]
    res = subprocess.run(cmd, capture_output=True, text=True, creationflags=_NO_WINDOW)
    if res.returncode != 0:
        raise VideoError(f"gif conversion failed: {res.stderr.strip()[-300:]}")
    return out
