from __future__ import annotations

import threading
from collections.abc import Sequence
from dataclasses import dataclass, field

import numpy as np

from faceswap.core.config import AppConfig, load_config
from faceswap.core.errors import NoFaceError
from faceswap.face import Face, FaceDetector, FaceRecognizer, similarity
from faceswap.media.image import thumbnail
from faceswap.media.watermark import add_label
from faceswap.models import ModelStore, SessionPool
from faceswap.pipeline.settings import Settings
from faceswap.processors import ContentFilter, FaceEnhancer, FaceSwapper, MaskBuilder


@dataclass
class SourceIdentity:
    embedding: np.ndarray
    count: int
    faces: list[np.ndarray] = field(default_factory=list)

    @staticmethod
    def merge(identities: Sequence[SourceIdentity]) -> SourceIdentity | None:
        if not identities:
            return None
        emb = np.mean([i.embedding for i in identities], axis=0)
        emb /= np.linalg.norm(emb) + 1e-8
        return SourceIdentity(emb, sum(i.count for i in identities), [f for i in identities for f in i.faces])


class Engine:
    def __init__(self, config: AppConfig | None = None, *, device: str | None = None):
        self.config = config or load_config()
        self.store = ModelStore(self.config.models_path)
        self.pool = SessionPool(self.store, device or self.config.device)
        self.detector = FaceDetector(self.pool)
        self._detectors = {self.detector.size: self.detector}
        self.recognizer = FaceRecognizer(self.pool)
        self.masks = MaskBuilder(self.pool)
        self.swapper = FaceSwapper(self.pool, self.masks)
        self.enhancer = FaceEnhancer(self.pool, self.masks.parser)
        self.filter = ContentFilter(self.pool)
        self.lock = threading.RLock()  # photo/video jobs; live mode doesn't take it

    def detect(self, frame: np.ndarray, threshold: float = 0.5, size: int = 640) -> list[Face]:
        detector = self._detectors.get(size) or self._detectors.setdefault(size, FaceDetector(self.pool, size))
        return detector.detect(frame, threshold)

    def embed(self, frame: np.ndarray, face: Face) -> np.ndarray:
        return self.recognizer.embed(frame, face)

    @staticmethod
    def thumbnail(frame: np.ndarray, face: Face, size: int = 160) -> np.ndarray:
        return thumbnail(frame, face.bbox, size)

    def build_identity(self, frames: Sequence[np.ndarray], *, check_content: bool = True) -> SourceIdentity:
        parts = []
        for frame in frames:
            if check_content:
                self.filter.check(frame)
            faces = self.detector.detect(frame, max_faces=1)
            if faces:
                parts.append(SourceIdentity(self.embed(frame, faces[0]), 1, [self.thumbnail(frame, faces[0])]))
        merged = SourceIdentity.merge(parts)
        if merged is None:
            raise NoFaceError("source")
        return merged

    def pick_targets(
        self, frame: np.ndarray, faces: list[Face], s: Settings, reference: np.ndarray | None = None
    ) -> list[Face]:
        if not faces:
            return []
        if s.target_mode == "largest":
            return [max(faces, key=lambda f: f.area)]
        if s.target_mode == "selected":
            return [faces[i] for i in s.selected if 0 <= i < len(faces)]
        if s.target_mode == "reference" and reference is not None:
            return [f for f in faces if similarity(self.embed(frame, f), reference) >= s.reference_threshold]
        return faces

    def swap_frame(
        self,
        frame: np.ndarray,
        identity: SourceIdentity,
        s: Settings,
        reference: np.ndarray | None = None,
        faces: list[Face] | None = None,
    ) -> tuple[np.ndarray, int]:
        # no content check or watermark here, see swap_image
        if faces is None:
            faces = self.detect(frame, s.det_threshold, s.det_size)
        targets = self.pick_targets(frame, faces, s, reference)
        latent = self.swapper.latent(identity.embedding)
        out = frame
        for face in targets:
            out = self._swap_one(out, face, latent, s)
        return out, len(targets)

    def _swap_one(self, frame: np.ndarray, face: Face, latent: np.ndarray, s: Settings) -> np.ndarray:
        out = self.swapper.swap(
            frame,
            face,
            latent,
            boost=s.boost,
            occlusion=s.occlusion,
            regions=s.mask_regions(),
            color_fix=s.color_fix,
            mask_blur=s.mask_blur,
        )
        if s.enhancer:
            out = self.enhancer.enhance(
                out, face, s.enhancer, s.enhancer_strength, s.codeformer_fidelity, regions=s.mask_regions()
            )
        return out

    def swap_image(
        self, frame: np.ndarray, identity: SourceIdentity, s: Settings, reference: np.ndarray | None = None
    ) -> tuple[np.ndarray, int]:
        self.filter.check(frame)
        with self.lock:
            out, n = self.swap_frame(frame, identity, s, reference)
        if n == 0:
            raise NoFaceError("target")
        return (add_label(out) if s.watermark else out), n

    def swap_mapped(self, frame: np.ndarray, mapping: dict[int, SourceIdentity], s: Settings) -> tuple[np.ndarray, int]:
        """Give each target face its own identity. Keys are face indices in left-to-right order."""
        self.filter.check(frame)
        with self.lock:
            faces = self.detect(frame, s.det_threshold, s.det_size)
            out, n = frame, 0
            for index, identity in sorted(mapping.items()):
                if 0 <= index < len(faces):
                    out = self._swap_one(out, faces[index], self.swapper.latent(identity.embedding), s)
                    n += 1
        if n == 0:
            raise NoFaceError("target")
        return (add_label(out) if s.watermark else out), n
