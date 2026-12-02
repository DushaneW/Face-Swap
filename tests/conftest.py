from __future__ import annotations

import shutil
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
