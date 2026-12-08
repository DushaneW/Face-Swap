import numpy as np
import pytest

from faceswap.media import read_image
from faceswap.media.image import encode_jpeg
from faceswap.pipeline import Engine
from faceswap.pipeline.live import LiveSession, ReusedParser


class CountingParser:
    def __init__(self):
        self.calls = 0

    def __call__(self, crop, regions):
        self.calls += 1
        return np.full(crop.shape[:2], self.calls, np.float32)


def test_mask_is_recomputed_every_n_frames():
    inner = CountingParser()
    parser = ReusedParser(inner, every=3)
    crop = np.zeros((128, 128, 3), np.uint8)
    values = [parser(crop, ("skin",))[0, 0] for _ in range(7)]
    assert values == [1, 1, 1, 2, 2, 2, 3]


def test_mask_is_recomputed_when_the_input_changes():
    inner = CountingParser()
    parser = ReusedParser(inner, every=10)
    parser(np.zeros((128, 128, 3), np.uint8), ("skin",))
    parser(np.zeros((256, 256, 3), np.uint8), ("skin",))  # quality changed
    parser(np.zeros((256, 256, 3), np.uint8), ("skin", "nose"))  # regions changed
    parser.reset()
    parser(np.zeros((256, 256, 3), np.uint8), ("skin", "nose"))
    assert inner.calls == 4


@pytest.mark.parametrize(("asked", "used"), [(1, 1), (2, 2), (4, 1), ("2", 2), (None, 1)])
def test_live_quality_is_limited_to_128_or_256(asked, used):
    settings = LiveSession.configure({"boost": asked, "enhancer": "codeformer"})
    assert settings.boost == used
    assert settings.enhancer is None


@pytest.fixture(scope="module")
def frames(data_dir):
    face = read_image(data_dir / "mona_lisa.jpg")
    out = []
    for i in range(12):
        canvas = np.full((720, 1280, 3), 60, np.uint8)
        dx = int(60 * np.sin(i / 3))
        canvas[120:600, 400 + dx : 880 + dx] = face
        out.append(canvas)
    return out


@pytest.mark.models
def test_live_session_swaps_every_frame(real_config, data_dir, frames):
    engine = Engine(real_config)
    identity = engine.build_identity([read_image(data_dir / "pearl_earring.jpg")])
    live = LiveSession(engine)
    results = [live.process(encode_jpeg(f), identity) for f in frames]
    assert all(r is not None and r.faces == 1 for r in results)


@pytest.mark.models
def test_a_missed_detection_keeps_the_swap_for_a_moment(real_config, data_dir, frames):
    engine = Engine(real_config)
    identity = engine.build_identity([read_image(data_dir / "pearl_earring.jpg")])
    live = LiveSession(engine)
    blank = np.full_like(frames[0], 60)
    assert live.swap(frames[0], identity, 1.0)[1] == 1
    assert live.swap(blank, identity, 1.1)[1] == 1  # detector missed one frame
    assert live.swap(blank, identity, 2.0)[1] == 0  # the person really left


@pytest.mark.models
def test_live_frame_without_a_face_passes_through(real_config, data_dir):
    engine = Engine(real_config)
    identity = engine.build_identity([read_image(data_dir / "pearl_earring.jpg")])
    blank = np.full((480, 640, 3), 90, np.uint8)
    out, n = LiveSession(engine).swap(blank, identity, 0.0)
    assert n == 0
    assert out is blank
