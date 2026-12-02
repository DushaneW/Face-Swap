from __future__ import annotations

import dataclasses
import os
import sys
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

if sys.version_info >= (3, 11):
    import tomllib
else:  # pragma: no cover
    import tomli as tomllib


def _default_home() -> Path:
    # editable checkout: keep models next to the code
    checkout = Path(__file__).resolve().parents[3]
    if (checkout / "pyproject.toml").is_file():
        return checkout
    base = os.environ.get("LOCALAPPDATA") or os.environ.get("XDG_DATA_HOME") or Path.home() / ".local" / "share"
    return Path(base) / "faceswap"


@dataclass
class AppConfig:
    home: Path = field(default_factory=_default_home)
    models_dir: Path | None = None
    device: str | None = None  # cuda | tensorrt | directml | coreml | rocm | cpu (None = auto)
    host: str = "127.0.0.1"
    port: int = 7860
    lang: str = "en"
    log_level: str = "INFO"
    max_upload_mb: int = 2048
    video_encoder: str = "auto"  # auto | libx264 | libx265 | h264_nvenc | hevc_nvenc | ...
    video_quality: int = 18  # CRF / CQ, lower is better
    model_mirror: str | None = None  # base URL of a folder with the .onnx files
    offline: bool = False  # never download, fail if a model is missing
    open_browser: bool = True

    def __post_init__(self) -> None:
        self.home = Path(self.home)
        if self.models_dir is not None:
            self.models_dir = Path(self.models_dir)

    @property
    def models_path(self) -> Path:
        return self.models_dir if self.models_dir is not None else self.home / "models"

    def update(self, **values: Any) -> AppConfig:
        names = {f.name for f in dataclasses.fields(self)}
        for key, value in values.items():
            if key in names and value is not None:
                setattr(self, key, value)
        self.__post_init__()
        return self


def _as_bool(value: str) -> bool:
    return value.strip().lower() in ("1", "true", "yes", "on")


_ENV_CASTS: dict[str, Callable[[str], Any]] = {
    "port": int,
    "max_upload_mb": int,
    "video_quality": int,
    "open_browser": _as_bool,
    "offline": _as_bool,
}


def load_config(path: str | os.PathLike[str] | None = None, **overrides: Any) -> AppConfig:
    cfg = AppConfig()
    toml_path = Path(path) if path else cfg.home / "faceswap.toml"
    if toml_path.is_file():
        with open(toml_path, "rb") as fh:
            cfg.update(**tomllib.load(fh))
    env = {}
    for f in dataclasses.fields(AppConfig):
        raw = os.environ.get(f"FACESWAP_{f.name.upper()}")
        if raw is not None:
            env[f.name] = _ENV_CASTS.get(f.name, str)(raw)
    if "FACESWAP_MODELS" in os.environ:  # legacy name
        env.setdefault("models_dir", os.environ["FACESWAP_MODELS"])
    cfg.update(**env)
    cfg.update(**overrides)
    return cfg
