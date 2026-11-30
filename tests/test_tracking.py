import numpy as np

from faceswap.face.tracking import FaceTracker, OneEuroFilter
from faceswap.face.types import Face


def _face(x: float, y: float, size: float = 100.0) -> Face:
    kps = np.array(
        [[x + 30, y + 40], [x + 70, y + 40], [x + 50, y + 60], [x + 35, y + 80], [x + 65, y + 80]], np.float32
    )
    return Face(np.array([x, y, x + size, y + size], np.float32), kps, 0.9)


def test_one_euro_reduces_jitter_when_still():
    rng = np.random.default_rng(1)
    f = OneEuroFilter(min_cutoff=1.0, beta=0.04)
    raw = 100 + rng.normal(0, 2.0, 120)
    out = np.array([float(f(np.array([v]), i / 30)[0]) for i, v in enumerate(raw)])
    assert out[30:].std() < raw[30:].std() * 0.5


def test_one_euro_follows_fast_motion_with_little_lag():
    f = OneEuroFilter(min_cutoff=1.0, beta=0.04)
    t = np.arange(60) / 30
    raw = 600 * t  # 600 px/s pan
    out = np.array([float(f(np.array([v]), ti)[0]) for v, ti in zip(raw, t, strict=False)])
    assert abs(out[-1] - raw[-1]) < 25  # under 25 px behind at 600 px/s


def test_first_sample_passes_through():
    f = OneEuroFilter()
    x = np.array([1.0, 2.0])
    assert np.allclose(f(x, 0.0), x)


def test_tracker_keeps_ids_for_moving_faces():
    tracker = FaceTracker(strength=0.5)
    ids = []
    for i in range(10):
        faces = tracker([_face(100 + 3 * i, 100), _face(400 - 3 * i, 120)], i / 30)
        ids.append(tuple(f.track_id for f in faces))
    assert len(set(ids)) == 1
    assert ids[0][0] != ids[0][1]


def test_tracker_drops_stale_tracks():
    tracker = FaceTracker(max_age=0.2)
    first = tracker([_face(100, 100)], 0.0)[0].track_id
    tracker([], 0.5)
    again = tracker([_face(100, 100)], 0.6)[0].track_id
    assert again != first


def test_zero_strength_leaves_landmarks_untouched():
    tracker = FaceTracker(strength=0.0)
    tracker([_face(100, 100)], 0.0)
    moved = _face(110, 100)
    expected = moved.kps.copy()
    assert np.allclose(tracker([moved], 1 / 30)[0].kps, expected)
