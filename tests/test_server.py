import io

import cv2
import numpy as np
import pytest
from fastapi.testclient import TestClient

from faceswap.pipeline import Engine
from faceswap.server import create_app


@pytest.fixture
def client(tmp_config, tmp_path):
    app = create_app(Engine(tmp_config), workdir=tmp_path / "work")
    with TestClient(app) as c:
        yield c


def _png(color=(40, 40, 40)) -> bytes:
    ok, buf = cv2.imencode(".png", np.full((32, 32, 3), color, np.uint8))
    assert ok
    return buf.tobytes()


def test_index_and_static(client):
    assert client.get("/").status_code == 200
    assert client.get("/static/js/main.js").status_code == 200


def test_security_headers(client):
    headers = client.get("/").headers
    assert "script-src 'self'" in headers["content-security-policy"]
    assert headers["x-content-type-options"] == "nosniff"


def test_health(client):
    assert client.get("/api/health").json()["ok"] is True


def test_status_shape_and_session_cookie(client):
    r = client.get("/api/status")
    body = r.json()
    assert r.status_code == 200
    assert "fs_sid" in client.cookies
    assert {"version", "device", "devices", "models", "session"} <= body.keys()
    assert body["session"]["consent"] is False
    assert all({"key", "ready", "size_mb"} <= m.keys() for m in body["models"])


def test_consent_roundtrip(client):
    assert client.post("/api/consent", json={"accepted": True}).json() == {"consent": True}
    assert client.get("/api/status").json()["session"]["consent"] is True


def test_jobs_require_consent(client):
    r = client.post("/api/jobs/photo", json={"selected": [0], "settings": {}})
    assert r.status_code == 403
    assert r.json() == {"error": "consent"}


def test_jobs_require_source_after_consent(client):
    client.post("/api/consent", json={"accepted": True})
    r = client.post("/api/jobs/photo", json={"selected": [0], "settings": {}})
    assert r.json() == {"error": "no_source"}


def test_unreadable_photo(client):
    r = client.post("/api/photo", files={"file": ("x.png", io.BytesIO(b"not an image"), "image/png")})
    assert r.status_code == 400
    assert r.json() == {"error": "unreadable"}


def test_unsupported_video_extension(client):
    r = client.post("/api/video", files={"file": ("x.gif", io.BytesIO(b"GIF89a"), "image/gif")})
    assert r.json() == {"error": "unsupported_video"}


def test_source_without_models_is_marked(client):
    r = client.post("/api/sources", files=[("files", ("a.png", io.BytesIO(_png()), "image/png"))])
    src = r.json()["sources"][0]
    assert src["status"] == "models_missing"
    assert src["w"] == 32
    sid = src["id"]
    assert client.delete(f"/api/sources/{sid}").json()["sources"] == []


def test_files_are_private_to_their_session(client, tmp_config, tmp_path):
    client.post("/api/sources", files=[("files", ("a.png", io.BytesIO(_png()), "image/png"))])
    url = client.get("/api/status").json()["session"]["sources"][0]["url"]
    assert client.get(url).status_code == 200
    other = TestClient(client.app)
    assert other.get(url).status_code == 404


def test_upload_limit_applies_to_photos(tmp_config, tmp_path):
    tmp_config.max_upload_mb = 1
    with TestClient(create_app(Engine(tmp_config), workdir=tmp_path / "w")) as c:
        r = c.post("/api/photo", files={"file": ("big.png", io.BytesIO(b"\0" * (2 << 20)), "image/png")})
    assert r.status_code == 413
    assert r.json() == {"error": "too_large"}


def test_temporary_files_are_removed_on_shutdown(tmp_config):
    app = create_app(Engine(tmp_config))
    root = app.state.ctx.sessions.root
    with TestClient(app) as c:
        c.post("/api/sources", files=[("files", ("a.png", io.BytesIO(_png()), "image/png"))])
        assert any(root.rglob("*.png"))
    assert not root.exists()


def test_given_workdir_is_kept(tmp_config, tmp_path):
    with TestClient(create_app(Engine(tmp_config), workdir=tmp_path / "work")) as c:
        c.get("/api/status")
    assert any((tmp_path / "work").iterdir())


def test_bad_device(client):
    assert client.post("/api/device", json={"device": "quantum"}).json() == {"error": "bad_device"}


def test_unknown_job(client):
    assert client.get("/api/jobs/doesnotexist").status_code == 404


def test_video_job_rejects_a_negative_start(client):
    client.post("/api/consent", json={"accepted": True})
    r = client.post("/api/jobs/video", json={"mode": "all", "start": -1, "max_seconds": 0, "settings": {}})
    assert r.status_code == 422


def test_status_lists_presets(client):
    presets = client.get("/api/status").json()["presets"]
    assert set(presets) == {"fast", "balanced", "best"}
    assert presets["best"]["boost"] == 4
