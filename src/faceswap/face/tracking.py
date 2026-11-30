from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from faceswap.face.types import Face


# Casiez et al., "1 Euro Filter", CHI 2012
class OneEuroFilter:
    def __init__(self, min_cutoff: float = 1.2, beta: float = 0.04, d_cutoff: float = 1.0):
        self.min_cutoff, self.beta, self.d_cutoff = min_cutoff, beta, d_cutoff
        self._x: np.ndarray | None = None
        self._dx: np.ndarray | None = None
        self._t = 0.0

    @staticmethod
    def _alpha(cutoff: float | np.ndarray, dt: float) -> float | np.ndarray:
        tau = 1.0 / (2 * np.pi * cutoff)
        return 1.0 / (1.0 + tau / dt)

    def reset(self) -> None:
        self._x = self._dx = None

    def __call__(self, x: np.ndarray, t: float) -> np.ndarray:
        if self._x is None or self._dx is None or t <= self._t:
            self._x, self._dx, self._t = x.astype(np.float64), np.zeros(x.shape, np.float64), t
            return x
        dt = t - self._t
        dx = (x - self._x) / dt
        a_d = self._alpha(self.d_cutoff, dt)
        self._dx = a_d * dx + (1 - a_d) * self._dx
        cutoff = self.min_cutoff + self.beta * np.abs(self._dx)
        a = self._alpha(cutoff, dt)
        self._x = a * x + (1 - a) * self._x
        self._t = t
        return self._x.astype(np.float32)


@dataclass
class _Track:
    id: int
    kps: OneEuroFilter
    bbox: OneEuroFilter
    center: np.ndarray
    last_seen: float


class FaceTracker:
    def __init__(self, strength: float = 0.6, beta: float = 0.04, max_age: float = 0.5, match_radius: float = 0.5):
        self.enabled = strength > 0
        self.min_cutoff = float(np.interp(strength, [0, 1], [6.0, 0.4]))
        self.beta = beta
        self.max_age = max_age
        self.match_radius = match_radius
        self._tracks: list[_Track] = []
        self._next_id = 1

    def __call__(self, faces: list[Face], t: float) -> list[Face]:
        used: set[int] = set()
        for face in faces:
            radius = self.match_radius * max(face.width, 1.0)
            best: _Track | None = None
            best_d = radius
            for tr in self._tracks:
                d = float(np.linalg.norm(tr.center - face.center))
                if tr.id not in used and d < best_d:
                    best, best_d = tr, d
            if best is None:
                best = _Track(
                    self._next_id,
                    OneEuroFilter(self.min_cutoff, self.beta),
                    OneEuroFilter(self.min_cutoff, self.beta),
                    face.center,
                    t,
                )
                self._next_id += 1
                self._tracks.append(best)
            used.add(best.id)
            if self.enabled:
                face.kps = best.kps(face.kps, t)
                face.bbox = best.bbox(face.bbox, t)
            face.track_id = best.id
            best.center, best.last_seen = face.center, t
        self._tracks = [tr for tr in self._tracks if t - tr.last_seen <= self.max_age]
        return faces

    def reset(self) -> None:
        self._tracks.clear()
