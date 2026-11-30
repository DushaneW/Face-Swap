import numpy as np

from faceswap.face.alignment import ARCFACE_112, ARCFACE_128, box_mask, estimate_affine, paste_back, warp_face
from faceswap.face.detector import nms
from faceswap.processors.color import match_color


def test_affine_maps_template_onto_itself():
    m = estimate_affine(ARCFACE_112, ARCFACE_112)
    assert np.allclose(m, [[1, 0, 0], [0, 1, 0]], atol=1e-4)


def test_inswapper_template_is_shifted():
    assert np.allclose(ARCFACE_128 - ARCFACE_112, [[8, 0]] * 5)


def test_box_mask_range_and_shape():
    m = box_mask(128, blur=0.3)
    assert m.shape == (128, 128)
    assert m.min() >= 0
    assert m.max() <= 1
    assert m[64, 64] > 0.99
    assert m[0, 0] < 0.05


def test_warp_and_paste_back_roundtrip(frame):
    kps = ARCFACE_112 * 2 + np.array([200, 80], np.float32)
    crop, matrix = warp_face(frame, kps, ARCFACE_112 * 2, 224)
    out = paste_back(frame, crop, np.ones((224, 224), np.float32), matrix)
    # pasting the unmodified crop back must leave the frame (nearly) unchanged
    assert np.abs(out.astype(int) - frame.astype(int)).mean() < 6


def test_paste_back_outside_frame_is_noop(frame):
    matrix = np.array([[1, 0, -5000], [0, 1, -5000]], np.float32)
    out = paste_back(frame, np.zeros((64, 64, 3), np.uint8), np.ones((64, 64), np.float32), matrix)
    assert out is frame


def test_nms_suppresses_overlaps():
    boxes = np.array([[0, 0, 100, 100], [5, 5, 105, 105], [300, 300, 400, 400]], np.float32)
    scores = np.array([0.9, 0.8, 0.7], np.float32)
    assert nms(boxes, scores, 0.4) == [0, 2]


def test_match_color_moves_mean_towards_reference():
    src = np.full((64, 64, 3), 60, np.uint8)
    src[::2] = 80
    ref = np.full((64, 64, 3), 170, np.uint8)
    ref[::2] = 190
    out = match_color(src, ref, np.ones((64, 64), np.float32))
    assert abs(out.mean() - ref.mean()) < abs(src.mean() - ref.mean()) / 4
