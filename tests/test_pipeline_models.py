import numpy as np
import pytest

from faceswap.core.errors import NoFaceError
from faceswap.face.types import Face
from faceswap.pipeline import Engine, Settings, SourceIdentity

pytestmark = pytest.mark.models


@pytest.fixture(scope="module")
def engine(real_config):
    return Engine(real_config)


def _fake_face() -> Face:
    kps = np.array([[300, 160], [360, 160], [330, 200], [305, 235], [355, 235]], np.float32)
    return Face(np.array([270, 110, 390, 270], np.float32), kps, 0.9)


def test_detector_finds_nothing_in_noise(engine, frame):
    assert engine.detect(frame) == []


def test_build_identity_without_face_raises(engine, frame):
    with pytest.raises(NoFaceError):
        engine.build_identity([frame])


def test_emap_shape(engine):
    assert engine.swapper.emap().shape == (512, 512)


@pytest.mark.parametrize("boost", [1, 2, 4])
def test_swap_changes_only_the_face_region(engine, frame, boost):
    face = _fake_face()
    identity = SourceIdentity(engine.embed(frame, face.copy()), 1)
    # face_parser off: on random noise the parser (correctly) finds no skin and would mask everything out
    settings = Settings(boost=boost, enhancer=None, face_parser=False)
    out, n = engine.swap_frame(frame, identity, settings, faces=[face])
    assert n == 1
    changed = np.argwhere((out != frame).any(-1))
    assert changed.size
    (y0, x0), (y1, x1) = changed.min(0), changed.max(0)
    assert x0 > 200
    assert x1 < 460
    assert y0 > 40
    assert y1 < 340


def test_content_filter_passes_noise(engine, frame):
    assert not engine.filter.is_explicit(frame)
