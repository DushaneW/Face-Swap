from __future__ import annotations

import sys
from datetime import datetime
from pathlib import Path

import cv2
import numpy as np
import pytest

from faceswap.cli.live import LiveStats, draw_hud, open_virtual_camera, snapshot_path
from faceswap.cli.main import main
from faceswap.core.errors import FaceSwapError
from faceswap.media.camera import CameraError, FileSource, open_source


@pytest.fixture
def clip(tmp_path, data_dir) -> Path:
    path = tmp_path / "clip.mp4"
    mona = cv2.imread(str(data_dir / "mona_lisa.jpg"))
    writer = cv2.VideoWriter(str(path), cv2.VideoWriter.fourcc(*"mp4v"), 20, (480, 480))
    for i in range(8):
        writer.write(np.roll(mona, i * 3, axis=1))
    writer.release()
    return path


def test_file_source_times_follow_the_file_rate(clip):
    src = FileSource(clip)
    times = []
    while (item := src.read()) is not None:
        frame, t = item
        assert frame.shape == (480, 480, 3)
        times.append(t)
    src.close()
    assert (src.width, src.height, round(src.fps)) == (480, 480, 20)
    assert times == pytest.approx([i / 20 for i in range(8)])


def test_file_source_loops(clip):
    src = FileSource(clip, loop=True)
    frames = [src.read() for _ in range(20)]
    src.close()
    assert all(f is not None for f in frames)


def test_open_source_rejects_a_missing_file(tmp_path):
    with pytest.raises(CameraError):
        open_source(str(tmp_path / "nope.mp4"))


def test_stats_fps_counts_the_last_second():
    stats = LiveStats()
    for i in range(30):
        stats.add(i / 20, 10.0 + i % 2, faces=i % 3)
    assert stats.frames == 30
    assert stats.swapped == 20
    assert stats.mean_ms == pytest.approx(10.5, abs=0.02)
    assert 10.0 < stats.recent_ms < 11.0
    assert stats.fps(29 / 20) == 21  # frames within the trailing second, both ends included


def test_hud_draws_in_the_corner_only():
    frame = np.full((200, 300, 3), 127, np.uint8)
    draw_hud(frame, "30 fps  20 ms")
    assert (frame[:40, :160] != 127).any()
    assert (frame[60:, :] == 127).all()


def test_snapshot_name_is_timestamped(tmp_path):
    assert snapshot_path(tmp_path, datetime(2026, 3, 4, 5, 6, 7)) == tmp_path / "faceswap-20260304-050607.png"


def test_virtual_camera_without_the_package(monkeypatch):
    monkeypatch.setitem(sys.modules, "pyvirtualcam", None)
    with pytest.raises(FaceSwapError, match="pip install"):
        open_virtual_camera(640, 480, 30)


@pytest.mark.models
def test_live_command_swaps_a_clip(real_config, data_dir, clip, capsys):
    argv = ["--models-dir", str(real_config.models_path), "live", "-s", str(data_dir / "pearl_earring.jpg")]
    argv += ["-i", str(clip), "--no-window", "--size", "256"]
    assert main(argv) == 0
    assert "8 frames, face swapped in 8" in capsys.readouterr().out
