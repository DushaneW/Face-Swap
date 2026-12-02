import cv2
import numpy as np
import pytest

from faceswap.core.errors import NoFaceError
from faceswap.face import similarity
from faceswap.media import probe, read_image
from faceswap.pipeline import Engine, Settings, VideoRenderer

pytestmark = pytest.mark.models


@pytest.fixture(scope="module")
def engine(real_config):
    return Engine(real_config)


@pytest.fixture(scope="module")
def target(data_dir):
    return read_image(data_dir / "mona_lisa.jpg")


@pytest.fixture(scope="module")
def identity(engine, data_dir):
    return engine.build_identity([read_image(data_dir / "pearl_earring.jpg")])


def _embedding(engine, img):
    face = max(engine.detect(img), key=lambda f: f.area)
    return engine.embed(img, face)


@pytest.mark.parametrize("boost", [1, 2])
def test_result_looks_like_the_source(engine, target, identity, boost):
    out, n = engine.swap_image(target, identity, Settings(boost=boost, enhancer=None, watermark=False))
    assert n == 1
    before = similarity(_embedding(engine, target), identity.embedding)
    after = similarity(_embedding(engine, out), identity.embedding)
    assert after > before + 0.2


def test_background_is_untouched(engine, target, identity):
    out, _ = engine.swap_image(target, identity, Settings(enhancer=None, watermark=False))
    face = max(engine.detect(target), key=lambda f: f.area)
    x1, y1, x2, y2 = face.bbox.astype(int)
    diff = (out.astype(int) - target.astype(int)).any(-1)
    diff[max(0, y1 - 40) : y2 + 40, max(0, x1 - 40) : x2 + 40] = False
    assert diff.mean() < 0.001


def test_keep_mouth_leaves_the_lips_alone(engine, target, identity):
    face = max(engine.detect(target), key=lambda f: f.area)
    (lx, ly), (rx, ry) = face.kps[3], face.kps[4]
    w = rx - lx  # mouth corners; the box below covers the lips only
    box = (slice(int(min(ly, ry) - 0.1 * w), int(max(ly, ry) + 0.1 * w)), slice(int(lx + 0.2 * w), int(rx - 0.2 * w)))

    def mouth_change(keep: bool) -> float:
        out, _ = engine.swap_image(target, identity, Settings(enhancer=None, watermark=False, keep_mouth=keep))
        return float(np.abs(out[box].astype(int) - target[box].astype(int)).mean())

    assert mouth_change(True) < mouth_change(False) * 0.25


def test_enhancer_does_not_touch_hair_beside_the_face(engine, target, identity):
    if not engine.store.is_present("gfpgan_1.4"):
        pytest.skip("gfpgan not downloaded")
    face = max(engine.detect(target), key=lambda f: f.area)
    x1, y1, x2, y2 = face.bbox.astype(int)
    beside = (slice(y1, y2), slice(max(0, x1 - (x2 - x1) // 3), x1))
    plain, _ = engine.swap_image(target, identity, Settings(enhancer=None, watermark=False))
    enhanced, _ = engine.swap_image(target, identity, Settings(enhancer="gfpgan", enhancer_strength=1, watermark=False))
    assert np.abs(enhanced[beside].astype(int) - plain[beside].astype(int)).mean() < 0.5


def test_each_face_gets_its_own_identity(engine, target, data_dir):
    pearl = read_image(data_dir / "pearl_earring.jpg")
    group = np.hstack([target, pearl])  # Mona Lisa left, Vermeer right
    mona_id = engine.build_identity([target])
    pearl_id = engine.build_identity([pearl])
    out, n = engine.swap_mapped(group, {0: pearl_id, 1: mona_id}, Settings(enhancer=None, watermark=False))
    assert n == 2
    left, right = sorted(engine.detect(out), key=lambda f: f.bbox[0])
    assert similarity(engine.embed(out, left), pearl_id.embedding) > similarity(
        engine.embed(out, left), mona_id.embedding
    )
    assert similarity(engine.embed(out, right), mona_id.embedding) > similarity(
        engine.embed(out, right), pearl_id.embedding
    )


def test_mapping_to_missing_faces_raises(engine, target, identity):
    with pytest.raises(NoFaceError):
        engine.swap_mapped(target, {5: identity}, Settings(enhancer=None))


def test_larger_detector_finds_small_faces(engine, target, identity):
    canvas = np.full((2160, 3840, 3), 90, np.uint8)
    for i, size in enumerate((120, 180, 260, 400)):
        canvas[400 : 400 + size, 300 + i * 700 : 300 + i * 700 + size] = cv2.resize(target, (size, size))
    _, default = engine.swap_frame(canvas, identity, Settings(enhancer=None))
    _, large = engine.swap_frame(canvas, identity, Settings(enhancer=None, det_size=1024))
    assert large == 4
    assert default < large


def test_watermark_is_added(engine, target, identity):
    plain, _ = engine.swap_image(target, identity, Settings(enhancer=None, watermark=False))
    marked, _ = engine.swap_image(target, identity, Settings(enhancer=None, watermark=True))
    h, w = plain.shape[:2]
    corner = (slice(int(h * 0.85), h), slice(int(w * 0.85), w))
    assert (plain[corner] != marked[corner]).any()


def test_video_render_keeps_every_frame(engine, target, identity, tmp_path, has_ffmpeg):
    clip = tmp_path / "pan.mp4"
    writer = cv2.VideoWriter(str(clip), cv2.VideoWriter.fourcc(*"mp4v"), 25, (480, 480))
    for i in range(20):
        writer.write(np.roll(target, 2 * i, axis=1))
    writer.release()

    out = tmp_path / "out.mp4"
    result = VideoRenderer(engine).render(clip, out, identity, Settings(boost=1, enhancer=None))
    assert result.frames == 20
    assert not result.partial
    assert probe(out).frames == 20

    segment = VideoRenderer(engine).render(
        clip, tmp_path / "seg.mp4", identity, Settings(boost=1, enhancer=None), start=0.4, max_seconds=0.2
    )
    assert segment.frames == 5
