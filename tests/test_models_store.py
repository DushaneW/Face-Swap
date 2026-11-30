import zlib
from pathlib import Path

import pytest

from faceswap.models import MODELS, ModelStore
from faceswap.models.registry import ModelSpec, Role, get
from faceswap.models.store import crc32_of


def test_registry_is_consistent():
    for key, spec in MODELS.items():
        assert spec.key == key
        assert spec.filename == f"{key}.onnx"
        assert spec.url.startswith("https://")
        assert spec.url.endswith(spec.filename)
        assert len(spec.crc32) == 8
        int(spec.crc32, 16)


def test_unknown_model_message():
    with pytest.raises(KeyError, match="expected one of"):
        get("nope")


def test_crc32_of(tmp_path: Path):
    p = tmp_path / "x.bin"
    p.write_bytes(b"faceswap" * 1000)
    assert crc32_of(p) == f"{zlib.crc32(b'faceswap' * 1000):08x}"


def test_verify_and_ledger(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    data = b"fake-weights" * 100
    spec = ModelSpec(
        "fake", "fake.onnx", "https://example.invalid/fake.onnx", f"{zlib.crc32(data):08x}", 1, Role.SWAPPER, "MIT"
    )
    monkeypatch.setitem(MODELS, "fake", spec)
    store = ModelStore(tmp_path)
    assert not store.verify("fake")
    store.path("fake").write_bytes(data)
    assert store.verify("fake")
    assert (tmp_path / ".verified.json").is_file()
    # tampering changes size/mtime, so the ledger no longer vouches for it
    store.path("fake").write_bytes(data + b"!")
    assert not store.verify("fake")


def test_missing_and_usage(tmp_path: Path):
    store = ModelStore(tmp_path)
    assert store.missing(["scrfd_2.5g"]) == ["scrfd_2.5g"]
    assert store.disk_usage_mb() == 0
