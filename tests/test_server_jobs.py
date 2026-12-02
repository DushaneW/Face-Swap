import time

import cv2
import numpy as np
import pytest
from fastapi.testclient import TestClient

from faceswap.pipeline import Engine
from faceswap.server import create_app

pytestmark = pytest.mark.models


@pytest.fixture(scope="module")
def client(real_config, tmp_path_factory):
    app = create_app(Engine(real_config), workdir=tmp_path_factory.mktemp("work"))
    with TestClient(app) as c:
        yield c


def test_models_are_warmed_up_at_startup(real_config, tmp_path):
    engine = Engine(real_config)
    with TestClient(create_app(engine, workdir=tmp_path)):
        deadline = time.time() + 30
        while len(engine.pool.loaded()) < 5 and time.time() < deadline:
            time.sleep(0.1)
    assert set(engine.pool.loaded()) >= {"scrfd_2.5g", "inswapper_128_fp16", "bisenet_resnet_34"}


def _upload(client, url, path, field="file"):
    with open(path, "rb") as fh:
        return client.post(url, files=[(field, (path.name, fh, "image/jpeg"))])


def _wait(client, job, timeout=60):
    deadline = time.time() + timeout
    while job["state"] == "running" and time.time() < deadline:
        time.sleep(0.2)
        job = client.get(f"/api/jobs/{job['id']}").json()
    return job


def test_photo_job(client, data_dir):
    session = _upload(client, "/api/sources", data_dir / "pearl_earring.jpg", "files").json()
    assert session["identity"] == 1
    session = _upload(client, "/api/photo", data_dir / "mona_lisa.jpg").json()
    assert len(session["photo"]["faces"]) == 1
    client.post("/api/consent", json={"accepted": True})

    job = client.post("/api/jobs/photo", json={"selected": [0], "settings": {"enhancer": None, "boost": 1}}).json()
    job = _wait(client, job)
    assert job["state"] == "done", job
    assert job["result"]["faces"] == 1

    png = client.get(job["result"]["url"])
    assert png.status_code == 200
    assert png.content[:8] == b"\x89PNG\r\n\x1a\n"

    session = client.get("/api/status").json()["session"]
    assert session["photo_result"]["url"] == job["result"]["url"]
    assert session["photo_result"]["of"] == session["photo"]["url"]


def test_detector_size_is_kept_for_the_job(client, data_dir):
    with open(data_dir / "mona_lisa.jpg", "rb") as fh:
        session = client.post("/api/photo?size=1024", files={"file": ("m.jpg", fh, "image/jpeg")}).json()
    assert session["photo"]["det_size"] == 1024
    assert client.post("/api/photo/detect", json={"threshold": 0.5, "size": 1000}).status_code == 422


def test_video_job_renders_the_requested_segment(client, data_dir, tmp_path, has_ffmpeg):
    clip = tmp_path / "clip.mp4"
    face = cv2.imread(str(data_dir / "mona_lisa.jpg"))
    writer = cv2.VideoWriter(str(clip), cv2.VideoWriter.fourcc(*"mp4v"), 25, (480, 480))
    for i in range(50):
        writer.write(np.roll(face, i, axis=1))
    writer.release()
    with open(clip, "rb") as fh:
        assert client.post("/api/video", files={"file": ("clip.mp4", fh, "video/mp4")}).status_code == 200

    body = {"mode": "all", "start": 1.0, "max_seconds": 0.4, "settings": {"boost": 1, "enhancer": None}}
    job = _wait(client, client.post("/api/jobs/video", json=body).json())
    assert job["state"] == "done", job
    assert job["result"]["frames"] == 10


def test_invalid_settings_are_rejected(client):
    r = client.post("/api/jobs/photo", json={"selected": [0], "settings": {"boost": 3}})
    assert r.json() == {"error": "bad_settings"}
