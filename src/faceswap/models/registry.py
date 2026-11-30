from __future__ import annotations

from dataclasses import dataclass
from enum import Enum

_ASSETS = "https://github.com/facefusion/facefusion-assets/releases/download"


class Role(str, Enum):
    DETECTOR = "face detection"
    RECOGNIZER = "face identity"
    SWAPPER = "face swap"
    PARSER = "face parsing mask"
    SAFETY = "content safety filter"
    OCCLUDER = "occlusion mask (hands, hair)"
    ENHANCER = "face enhancer"


@dataclass(frozen=True)
class ModelSpec:
    key: str
    filename: str
    url: str
    crc32: str  # from the upstream .hash file
    size_mb: int
    role: Role
    license: str
    required: bool = False

    @property
    def purpose(self) -> str:
        return self.role.value


def _spec(key: str, release: str, crc: str, size: int, role: Role, license_: str, required: bool = False) -> ModelSpec:
    filename = f"{key}.onnx"
    return ModelSpec(key, filename, f"{_ASSETS}/{release}/{filename}", crc, size, role, license_, required)


_INSIGHTFACE = "InsightFace, non-commercial"

MODELS: dict[str, ModelSpec] = {
    m.key: m
    for m in (
        _spec("scrfd_2.5g", "models-3.0.0", "d0266d7d", 3, Role.DETECTOR, _INSIGHTFACE, True),
        _spec("arcface_w600k_r50", "models-3.0.0", "1f5fefb8", 166, Role.RECOGNIZER, _INSIGHTFACE, True),
        _spec("inswapper_128_fp16", "models-3.0.0", "32500ff1", 265, Role.SWAPPER, _INSIGHTFACE, True),
        _spec("bisenet_resnet_34", "models-3.0.0", "35d17a50", 89, Role.PARSER, "MIT", True),
        _spec("open_nsfw", "models-3.0.0", "657acb5a", 23, Role.SAFETY, "BSD-2-Clause", True),
        _spec("xseg_1", "models-3.1.0", "f207afe3", 67, Role.OCCLUDER, "GPL-3.0 (DeepFaceLab)"),
        _spec("gfpgan_1.4", "models-3.0.0", "5a6c6364", 325, Role.ENHANCER, "Apache-2.0 (+ StyleGAN2 terms)"),
        _spec("codeformer", "models-3.0.0", "1456f3ab", 360, Role.ENHANCER, "S-Lab License 1.0, non-commercial"),
        _spec("gpen_bfr_512", "models-3.0.0", "30505711", 271, Role.ENHANCER, "Alibaba, non-commercial"),
    )
}

REQUIRED: tuple[str, ...] = tuple(k for k, m in MODELS.items() if m.required)

ENHANCER_MODELS: dict[str, str] = {"gfpgan": "gfpgan_1.4", "codeformer": "codeformer", "gpen": "gpen_bfr_512"}


def get(key: str) -> ModelSpec:
    try:
        return MODELS[key]
    except KeyError as exc:
        raise KeyError(f"unknown model '{key}', expected one of: {', '.join(MODELS)}") from exc
