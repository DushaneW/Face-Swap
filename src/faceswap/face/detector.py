from __future__ import annotations

import cv2
import numpy as np

from faceswap.face.types import Face
from faceswap.models.runtime import SessionPool


def nms(boxes: np.ndarray, scores: np.ndarray, thresh: float) -> list[int]:
    x1, y1, x2, y2 = boxes.T
    areas = (x2 - x1 + 1) * (y2 - y1 + 1)
    order = scores.argsort()[::-1]
    keep: list[int] = []
    while order.size:
        i = int(order[0])
        keep.append(i)
        xx1 = np.maximum(x1[i], x1[order[1:]])
        yy1 = np.maximum(y1[i], y1[order[1:]])
        xx2 = np.minimum(x2[i], x2[order[1:]])
        yy2 = np.minimum(y2[i], y2[order[1:]])
        inter = np.maximum(0, xx2 - xx1 + 1) * np.maximum(0, yy2 - yy1 + 1)
        iou = inter / (areas[i] + areas[order[1:]] - inter)
        order = order[1:][iou <= thresh]
    return keep


class FaceDetector:
    MODEL = "scrfd_2.5g"
    STRIDES = (8, 16, 32)
    ANCHORS_PER_CELL = 2
    NMS_IOU = 0.4

    def __init__(self, pool: SessionPool, size: int = 640):
        if size % 32:
            raise ValueError("detector size must be a multiple of 32")
        self.pool = pool
        self.size = size
        self._anchors: dict[tuple[int, int], np.ndarray] = {}

    def _anchor_centers(self, cells: int, stride: int) -> np.ndarray:
        key = (cells, stride)
        if key not in self._anchors:
            ys, xs = np.mgrid[:cells, :cells]
            centers = np.stack([xs, ys], axis=-1).astype(np.float32)
            centers = (centers * stride).reshape(-1, 2)
            self._anchors[key] = np.repeat(centers, self.ANCHORS_PER_CELL, axis=0)
        return self._anchors[key]

    def detect(self, frame: np.ndarray, threshold: float = 0.5, max_faces: int = 0) -> list[Face]:
        session = self.pool.get(self.MODEL)
        size = self.size
        h, w = frame.shape[:2]
        scale = size / max(h, w)
        resized = cv2.resize(frame, (max(1, int(w * scale)), max(1, int(h * scale))))
        canvas = np.zeros((size, size, 3), np.uint8)
        canvas[: resized.shape[0], : resized.shape[1]] = resized
        blob = cv2.dnn.blobFromImage(canvas, 1 / 128, (size, size), (127.5, 127.5, 127.5), swapRB=True)
        outputs = session.run(None, {session.get_inputs()[0].name: blob})
        outputs = [o[0] if o.ndim == 3 else o for o in outputs]

        n = len(self.STRIDES)
        boxes, landmarks, scores = [], [], []
        for i, stride in enumerate(self.STRIDES):
            score = outputs[i].reshape(-1)
            keep = np.where(score >= threshold)[0]
            if not keep.size:
                continue
            anchors = self._anchor_centers(size // stride, stride)
            dist = outputs[i + n] * stride
            kps = outputs[i + 2 * n] * stride
            box = np.stack(
                [
                    anchors[:, 0] - dist[:, 0],
                    anchors[:, 1] - dist[:, 1],
                    anchors[:, 0] + dist[:, 2],
                    anchors[:, 1] + dist[:, 3],
                ],
                axis=-1,
            )
            pts = np.stack([anchors[:, j % 2] + kps[:, j] for j in range(10)], axis=-1).reshape(-1, 5, 2)
            boxes.append(box[keep])
            landmarks.append(pts[keep])
            scores.append(score[keep])
        if not boxes:
            return []

        all_boxes = np.concatenate(boxes) / scale
        all_kps = np.concatenate(landmarks) / scale
        all_scores = np.concatenate(scores)
        faces = [Face(all_boxes[i], all_kps[i], float(all_scores[i])) for i in nms(all_boxes, all_scores, self.NMS_IOU)]
        if max_faces:
            faces = sorted(faces, key=lambda f: f.area, reverse=True)[:max_faces]
        # left to right, so face numbers in the UI stay stable
        faces.sort(key=lambda f: (float(f.bbox[0]), float(f.bbox[1])))
        return faces
