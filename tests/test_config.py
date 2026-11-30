from pathlib import Path

import pytest

from faceswap.core.config import load_config


def test_precedence_toml_env_override(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    toml = tmp_path / "faceswap.toml"
    toml.write_text('port = 9000\nlang = "pl"\nvideo_encoder = "libx265"\n')
    monkeypatch.setenv("FACESWAP_PORT", "9100")
    cfg = load_config(toml, lang="en")
    assert cfg.port == 9100  # env beats file
    assert cfg.lang == "en"  # explicit override beats env and file
    assert cfg.video_encoder == "libx265"


def test_models_dir_defaults_under_home(tmp_path: Path):
    cfg = load_config(tmp_path / "missing.toml", home=tmp_path)
    assert cfg.models_path == tmp_path / "models"


def test_legacy_env_name(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("FACESWAP_MODELS", str(tmp_path / "m"))
    assert load_config(tmp_path / "missing.toml").models_path == tmp_path / "m"
