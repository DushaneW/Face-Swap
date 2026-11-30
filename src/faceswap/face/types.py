from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np


@dataclass
class Face:
    bbox: np.ndarray  # x1, y1, x2, y2
    kps: np.ndarray  # 5x2: left eye, right eye, nose, left mouth, right mouth
    score: float
    embedding: np.ndarray | None = field(default=None, repr=False)  # normalised
    track_id: int | None = None

    @property
    def width(self) -> float:
        return float(max(self.bbox[2] - self.bbox[0], 0))

    @property
    def height(self) -> float:
        return float(max(self.bbox[3] - self.bbox[1], 0))

    @property
    def area(self) -> float:
        return self.width * self.height

    @property
    def center(self) -> np.ndarray:
        return (self.bbox[:2] + self.bbox[2:]) / 2

    def copy(self) -> Face:
        return Face(
            self.bbox.copy(),
            self.kps.copy(),
            self.score,
            None if self.embedding is None else self.embedding.copy(),
            self.track_id,
        )


def similarity(a: np.ndarray, b: np.ndarray) -> float:
    return float(np.dot(a, b))
