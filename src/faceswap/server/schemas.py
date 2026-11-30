from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field


class DeviceIn(BaseModel):
    device: str


class ConsentIn(BaseModel):
    accepted: bool


class DetectIn(BaseModel):
    threshold: float = Field(0.5, ge=0.05, le=0.95)


class ReferenceIn(BaseModel):
    t: float = Field(0.0, ge=0)
    index: int = Field(0, ge=0)
    threshold: float = Field(0.5, ge=0.05, le=0.95)


class PhotoJobIn(BaseModel):
    selected: list[int] = Field(default_factory=list)
    settings: dict[str, Any] = Field(default_factory=dict)


class VideoJobIn(BaseModel):
    mode: Literal["all", "largest", "reference"] = "all"
    max_seconds: float = Field(0, ge=0)
    settings: dict[str, Any] = Field(default_factory=dict)


class ModelsJobIn(BaseModel):
    scope: str = "required"  # required | all | <model key>
