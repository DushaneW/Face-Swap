from __future__ import annotations

import shutil
import struct
import zlib
from collections.abc import Callable
from pathlib import Path

import numpy as np
import pytest

from faceswap.core.config import AppConfig, load_config
from faceswap.models import REQUIRED, ModelStore

REPO_MODELS = Path(__file__).resolve().parents[1] / "models"
DATA = Path(__file__).resolve().parent / "data"


@pytest.fixture
def tmp_config(tmp_path: Path) -> AppConfig:
    return AppConfig(home=tmp_path, models_dir=tmp_path / "models", device="cpu")


@pytest.fixture
def frame() -> np.ndarray:
    rng = np.random.default_rng(0)
    return rng.integers(0, 255, (360, 640, 3), dtype=np.uint8)


@pytest.fixture(scope="session")
def real_config() -> AppConfig:
    """Config pointing at the developer's downloaded models; tests using it skip when they are absent."""
    cfg = load_config(models_dir=REPO_MODELS)
    if ModelStore(cfg.models_path).missing(REQUIRED):
        pytest.skip("required models not downloaded (run: faceswap models download)")
    return cfg


@pytest.fixture(scope="session")
def data_dir() -> Path:
    return DATA


@pytest.fixture(scope="session")
def has_ffmpeg() -> bool:
    from faceswap.media.ffmpeg import ffmpeg_path

    if not ffmpeg_path() or not shutil.which("ffprobe"):
        pytest.skip("ffmpeg/ffprobe not installed")
    return True


@pytest.fixture(scope="session")
def png_bomb() -> Callable[[int, int], bytes]:
    """A tiny PNG whose header claims a huge size (a decompression bomb)."""

    def chunk(kind: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))

    def make(width: int, height: int) -> bytes:
        ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
        idat = zlib.compress(b"\x00" * 1024)
        return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", idat) + chunk(b"IEND", b"")

    return make
