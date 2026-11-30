from __future__ import annotations

import cv2
import numpy as np

from faceswap.face.alignment import ARCFACE_112, warp_face
from faceswap.face.types import Face
from faceswap.models.runtime import SessionPool


class FaceRecognizer:
    MODEL = "arcface_w600k_r50"

    def __init__(self, pool: SessionPool):
        self.pool = pool

    def embed(self, frame: np.ndarray, face: Face) -> np.ndarray:
        if face.embedding is None:
            session = self.pool.get(self.MODEL)
            crop, _ = warp_face(frame, face.kps, ARCFACE_112, 112)
            blob = cv2.dnn.blobFromImage(crop, 1 / 127.5, (112, 112), (127.5, 127.5, 127.5), swapRB=True)
            emb = session.run(None, {session.get_inputs()[0].name: blob})[0][0]
            face.embedding = emb / (np.linalg.norm(emb) + 1e-8)
        return face.embedding
