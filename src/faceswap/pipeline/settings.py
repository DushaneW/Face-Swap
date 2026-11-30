from __future__ import annotations

import dataclasses
from dataclasses import dataclass, field
from typing import Any, Literal

from faceswap.models.registry import ENHANCER_MODELS
from faceswap.processors.masks import DEFAULT_REGIONS, PARSER_REGIONS

TargetMode = Literal["all", "largest", "selected", "reference"]


@dataclass
class Settings:
    target_mode: TargetMode = "all"
    selected: tuple[int, ...] = ()  # face indices for "selected"
    reference_threshold: float = 0.35  # cosine similarity for "reference"
    det_threshold: float = 0.5
    boost: int = 2  # 1 = 128px, 2 = 256px, 4 = 512px
    occlusion: bool = False
    face_parser: bool = True
    regions: tuple[str, ...] = DEFAULT_REGIONS
    color_fix: bool = True
    mask_blur: float = 0.3
    enhancer: str | None = "gfpgan"  # None | gfpgan | codeformer | gpen
    enhancer_strength: float = 0.7
    codeformer_fidelity: float = 0.7
    watermark: bool = True
    smoothing: float = 0.6  # 0 = off
    extra: dict[str, Any] = field(default_factory=dict, repr=False)

    def __post_init__(self) -> None:
        self.validate()

    def validate(self) -> None:
        if self.target_mode not in ("all", "largest", "selected", "reference"):
            raise ValueError(f"target_mode: unknown '{self.target_mode}'")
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
        names = {f.name for f in dataclasses.fields(cls)} - {"extra"}
        values = {k: v for k, v in (data or {}).items() if k in names}
        if values.get("enhancer") in ("", "none", "off"):
            values["enhancer"] = None
        if "boost" in values:
            values["boost"] = int(values["boost"])
        if "regions" in values:
            values["regions"] = tuple(values["regions"])
        values.update(override)
        return cls(**values)

    def to_dict(self) -> dict[str, Any]:
        d = dataclasses.asdict(self)
        d.pop("extra")
        return d

    def required_models(self) -> list[str]:
        from faceswap.models.registry import REQUIRED

        keys = list(REQUIRED)
        if self.occlusion:
            keys.append("xseg_1")
        if self.enhancer:
            keys.append(ENHANCER_MODELS[self.enhancer])
        return keys


PRESETS: dict[str, dict[str, Any]] = {
    "fast": {"boost": 1, "enhancer": None},
    "balanced": {"boost": 2, "enhancer": "gfpgan", "enhancer_strength": 0.7},
    "best": {"boost": 4, "enhancer": "codeformer", "codeformer_fidelity": 0.7, "occlusion": True},
    "live": {"boost": 1, "enhancer": None, "watermark": False},
}


def preset(name: str, **override: Any) -> Settings:
    if name not in PRESETS:
        raise KeyError(f"unknown preset '{name}', expected one of: {', '.join(PRESETS)}")
    return Settings.from_dict(PRESETS[name], **override)
