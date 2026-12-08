from __future__ import annotations

import dataclasses
from dataclasses import dataclass
from typing import Any, Literal

from faceswap.models.registry import ENHANCER_MODELS, REQUIRED
from faceswap.processors.masks import DEFAULT_REGIONS, PARSER_REGIONS

MOUTH_REGIONS = frozenset({"mouth", "upper-lip", "lower-lip"})

TargetMode = Literal["all", "largest", "selected", "reference"]


@dataclass
class Settings:
    target_mode: TargetMode = "all"
    selected: tuple[int, ...] = ()  # face indices for "selected"
    reference_threshold: float = 0.35  # cosine similarity for "reference"
    det_threshold: float = 0.5
    det_size: int = 640  # raise to 1024+ for small faces in large group photos
    boost: int = 2  # 1 = 128px, 2 = 256px, 4 = 512px
    occlusion: bool = False
    face_parser: bool = True
    regions: tuple[str, ...] = DEFAULT_REGIONS
    keep_mouth: bool = False  # keeps the target's lips, helps lip sync in videos
    color_fix: bool = True
    mask_blur: float = 0.3
    enhancer: str | None = "gfpgan"  # None | gfpgan | codeformer | gpen
    enhancer_strength: float = 0.7
    codeformer_fidelity: float = 0.7
    watermark: bool = True
    smoothing: float = 0.6  # 0 = off

    def __post_init__(self) -> None:
        self.validate()

    def validate(self) -> None:
        if self.target_mode not in ("all", "largest", "selected", "reference"):
            raise ValueError(f"target_mode: unknown '{self.target_mode}'")
        if not 320 <= self.det_size <= 1600 or self.det_size % 32:
            raise ValueError("det_size must be a multiple of 32 between 320 and 1600")
        if self.boost not in (1, 2, 4):
            raise ValueError("boost must be 1, 2 or 4")
        if self.enhancer is not None and self.enhancer not in ENHANCER_MODELS:
            raise ValueError(f"enhancer: unknown '{self.enhancer}'")
        unknown = set(self.regions) - set(PARSER_REGIONS)
        if unknown:
            raise ValueError(f"regions: unknown {sorted(unknown)}")
        for name in (
            "reference_threshold",
            "det_threshold",
            "mask_blur",
            "enhancer_strength",
            "codeformer_fidelity",
            "smoothing",
        ):
            value = getattr(self, name)
            if not 0.0 <= float(value) <= 1.0:
                raise ValueError(f"{name} must be within 0..1, got {value}")
        self.selected = tuple(int(i) for i in self.selected)

    @classmethod
    def from_dict(cls, data: dict[str, Any] | None, **override: Any) -> Settings:
        names = {f.name for f in dataclasses.fields(cls)}
        values = {k: v for k, v in (data or {}).items() if k in names and k not in override}
        if values.get("enhancer") in ("", "none", "off"):
            values["enhancer"] = None
        for key in ("boost", "det_size"):
            if key in values:
                values[key] = int(values[key])
        if "regions" in values:
            values["regions"] = tuple(values["regions"])
        values.update(override)
        return cls(**values)

    def to_dict(self) -> dict[str, Any]:
        return dataclasses.asdict(self)

    def mask_regions(self) -> tuple[str, ...] | None:
        if not self.face_parser:
            return None
        if self.keep_mouth:
            return tuple(r for r in self.regions if r not in MOUTH_REGIONS)
        return self.regions

    def required_models(self) -> list[str]:
        keys = list(REQUIRED)
        if self.occlusion:
            keys.append("xseg_1")
        if self.enhancer:
            keys.append(ENHANCER_MODELS[self.enhancer])
        return keys


PRESETS: dict[str, dict[str, Any]] = {
    "fast": {"boost": 1, "enhancer": None, "occlusion": False},
    "balanced": {"boost": 2, "enhancer": "gfpgan", "enhancer_strength": 0.7, "occlusion": False},
    "best": {"boost": 4, "enhancer": "codeformer", "codeformer_fidelity": 0.7, "occlusion": True},
    "live": {"boost": 1, "enhancer": None, "watermark": False},
}


def preset(name: str, **override: Any) -> Settings:
    if name not in PRESETS:
        raise KeyError(f"unknown preset '{name}', expected one of: {', '.join(PRESETS)}")
    return Settings.from_dict(PRESETS[name], **override)
