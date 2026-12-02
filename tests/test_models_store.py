import functools
import http.server
import json
import threading
import zlib
from pathlib import Path

import pytest

from faceswap.core.errors import ModelError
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


def _serve(folder: Path):
    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(folder))
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server


def _fake_model(monkeypatch: pytest.MonkeyPatch, data: bytes) -> None:
    spec = ModelSpec(
        "fake", "fake.onnx", "https://example.invalid/fake.onnx", f"{zlib.crc32(data):08x}", 1, Role.SWAPPER, "MIT"
    )
    monkeypatch.setitem(MODELS, "fake", spec)


def test_download_from_a_mirror_is_verified(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    data = b"weights" * 10_000
    _fake_model(monkeypatch, data)
    (tmp_path / "mirror").mkdir()
    (tmp_path / "mirror" / "fake.onnx").write_bytes(data)
    server = _serve(tmp_path / "mirror")
    try:
        store = ModelStore(tmp_path / "models", mirror=f"http://127.0.0.1:{server.server_port}/")
        assert store.url("fake").endswith(f":{server.server_port}/fake.onnx")
        assert store.ensure("fake").read_bytes() == data
        assert store.verify("fake")
    finally:
        server.shutdown()


def test_corrupt_download_is_rejected(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    _fake_model(monkeypatch, b"the real file")
    (tmp_path / "mirror").mkdir()
    (tmp_path / "mirror" / "fake.onnx").write_bytes(b"something else")
    server = _serve(tmp_path / "mirror")
    try:
        store = ModelStore(tmp_path / "models", mirror=f"http://127.0.0.1:{server.server_port}")
        with pytest.raises(ModelError, match="checksum mismatch"):
            store.ensure("fake")
        assert not store.is_present("fake")
    finally:
        server.shutdown()


def test_offline_mode_never_downloads(tmp_path: Path):
    with pytest.raises(ModelError) as exc:
        ModelStore(tmp_path, offline=True).ensure("scrfd_2.5g")
    assert exc.value.code == "models_missing"


def test_remove_and_clean(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    data = b"x" * 100
    _fake_model(monkeypatch, data)
    store = ModelStore(tmp_path)
    store.path("fake").write_bytes(data)
    assert store.verify("fake")
    (tmp_path / "other.onnx.part").write_bytes(b"half")
    (tmp_path / "inswapper_emap.npy").write_bytes(b"cache")

    assert [p.name for p in sorted(store.clean())] == ["inswapper_emap.npy", "other.onnx.part"]
    assert store.is_present("fake")
    assert store.remove("fake")
    assert not store.is_present("fake")
    assert "fake" not in json.loads((tmp_path / ".verified.json").read_text())
    assert not store.remove("fake")
