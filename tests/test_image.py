import cv2
import numpy as np
import pytest
from PIL import Image

from faceswap.core.errors import ImageTooLargeError
from faceswap.media.image import decode_image, read_image, write_image


@pytest.mark.parametrize("size", [(20_000, 20_000), (60_000, 60_000)])
def test_huge_images_are_rejected_before_decoding(size, png_bomb):
    with pytest.raises(ImageTooLargeError):
        decode_image(png_bomb(*size))


def test_normal_image_roundtrip(tmp_path, frame):
    path = write_image(frame, tmp_path / "x.png")
    assert np.array_equal(read_image(path), frame)


def test_png_carries_provenance(tmp_path, frame):
    path = write_image(frame, tmp_path / "x.png")
    with Image.open(path) as img:
        assert "AI-generated" in img.text["Description"]


def test_unicode_path(tmp_path, frame):
    path = tmp_path / "zdjęcie ąę.jpg"
    write_image(frame, path)
    assert read_image(path).shape == frame.shape


def test_garbage_is_none():
    assert decode_image(b"definitely not an image") is None


def test_bmp_decodes():
    buf = cv2.imencode(".bmp", np.zeros((4, 4, 3), np.uint8))[1]
    assert decode_image(buf.tobytes()).shape == (4, 4, 3)
