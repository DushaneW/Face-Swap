from __future__ import annotations

import statistics
import time
from collections.abc import Callable
from dataclasses import dataclass

import numpy as np

from faceswap.face.alignment import ARCFACE_128, warp_face
from faceswap.pipeline.engine import Engine, SourceIdentity
from faceswap.pipeline.settings import Settings


@dataclass
class Timing:
    stage: str
    median_ms: float
    p95_ms: float

    @property
    def fps(self) -> float:
        return 1000.0 / self.median_ms if self.median_ms else 0.0


def _measure(fn: Callable[[], object], runs: int, warmup: int = 3) -> tuple[float, float]:
    for _ in range(warmup):
        fn()
    samples = []
    for _ in range(runs):
        t = time.perf_counter()
        fn()
        samples.append((time.perf_counter() - t) * 1000)
    samples.sort()
    return statistics.median(samples), samples[min(len(samples) - 1, int(len(samples) * 0.95))]


def run_benchmark(engine: Engine, frame: np.ndarray, identity: SourceIdentity, runs: int = 20) -> list[Timing]:
    faces = engine.detect(frame)
    if not faces:
        raise ValueError("benchmark image has no detectable face")
    face = faces[0]
    latent = engine.swapper.latent(identity.embedding)
    crop, _ = warp_face(frame, face.kps, ARCFACE_128, 128)

    stages: list[tuple[str, Callable[[], object]]] = [
        ("detect (640px)", lambda: engine.detect(frame)),
        ("inswapper (1 tile)", lambda: engine.swapper._run_tiles(crop[None], latent)),
        ("face parser", lambda: engine.masks.parser(crop)),
    ]

    def full_swap(settings: Settings) -> Callable[[], object]:
        return lambda: engine.swap_frame(frame, identity, settings, faces=[face.copy()])

    for boost, label in ((1, "128px"), (2, "256px"), (4, "512px")):
        stages.append((f"full swap {label}", full_swap(Settings(boost=boost, enhancer=None))))
    if engine.store.is_present("gfpgan_1.4"):
        stages.append(("gfpgan enhance", lambda: engine.enhancer.enhance(frame, face, "gfpgan")))

    out = []
    for name, fn in stages:
        median, p95 = _measure(fn, runs)
        out.append(Timing(name, median, p95))
    return out
