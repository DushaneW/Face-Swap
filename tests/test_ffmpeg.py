import subprocess

import numpy as np

from faceswap.media.ffmpeg import VideoInfo, VideoWriter, ffmpeg_path, iter_frames, probe, to_gif


def _make_clip(path, seconds=1, size="320x240", fps=25):
    subprocess.run(
        [
            ffmpeg_path(),
            "-v",
            "error",
            "-y",
            "-f",
            "lavfi",
            "-i",
            f"testsrc=s={size}:r={fps}:d={seconds}",
            "-f",
            "lavfi",
            "-i",
            f"sine=f=440:d={seconds}",
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            "-c:a",
            "aac",
            "-shortest",
            str(path),
        ],
        check=True,
    )


def test_probe_and_decode(tmp_path, has_ffmpeg):
    clip = tmp_path / "clip.mp4"
    _make_clip(clip)
    info = probe(clip)
    assert (info.width, info.height) == (320, 240)
    assert round(info.fps) == 25
    assert info.has_audio
    frames = list(iter_frames(clip, info, limit=10))
    assert len(frames) == 10
    assert frames[0].shape == (240, 320, 3)


def test_write_roundtrip_keeps_audio_and_count(tmp_path, has_ffmpeg):
    clip = tmp_path / "clip.mp4"
    _make_clip(clip)
    info = probe(clip)
    out = tmp_path / "out.mp4"
    with VideoWriter(out, info, audio_from=clip, encoder="libx264") as writer:
        for frame in iter_frames(clip, info):
            writer.write(np.ascontiguousarray(frame[:, ::-1]))
    result = probe(out)
    assert result.frames == info.frames
    assert result.has_audio


def test_odd_frame_size_is_padded(tmp_path, has_ffmpeg):
    info = VideoInfo(width=321, height=241, fps=25, frames=5, duration=0.2, has_audio=False)
    out = tmp_path / "odd.mp4"
    with VideoWriter(out, info, encoder="libx264") as writer:
        for _ in range(5):
            writer.write(np.zeros((241, 321, 3), np.uint8))
    result = probe(out)
    assert (result.width, result.height) == (322, 242)
    assert result.frames == 5


def test_writer_creates_missing_folders(tmp_path, has_ffmpeg):
    info = VideoInfo(width=64, height=64, fps=25, frames=2, duration=0.08, has_audio=False)
    out = tmp_path / "a" / "b" / "out.mp4"
    with VideoWriter(out, info, encoder="libx264") as writer:
        writer.write(np.zeros((64, 64, 3), np.uint8))
    assert out.is_file()


def test_to_gif(tmp_path, has_ffmpeg):
    clip = tmp_path / "clip.mp4"
    _make_clip(clip)
    gif = to_gif(clip, tmp_path / "out.gif", fps=10, width=160)
    assert gif.read_bytes()[:6] == b"GIF89a"
    info = probe(gif)
    assert info.width == 160
    assert 8 <= info.frames <= 11
