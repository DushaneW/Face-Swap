import json

import cv2
import numpy as np
import pytest

from faceswap import __version__
from faceswap.cli.main import _settings, build_parser, main


def test_version(capsys):
    with pytest.raises(SystemExit):
        build_parser().parse_args(["--version"])
    assert __version__ in capsys.readouterr().out


def test_models_list(tmp_path, capsys):
    assert main(["--models-dir", str(tmp_path), "models", "list"]) == 0
    out = capsys.readouterr().out
    assert "inswapper_128_fp16" in out
    assert "required" in out


def test_models_verify_reports_missing(tmp_path, capsys):
    assert main(["--models-dir", str(tmp_path), "models", "verify", "required"]) == 0
    assert "not downloaded" in capsys.readouterr().out


@pytest.mark.parametrize("cmd", [["swap", "-t", "x"], ["batch", "-s", "a"]])
def test_required_arguments(cmd):
    with pytest.raises(SystemExit):
        build_parser().parse_args(cmd)


@pytest.mark.parametrize("cmd", [["swap", "-t", "x", "-o", "y"], ["batch", "-i", "in", "-o", "out"]])
def test_a_source_face_is_needed(tmp_path, cmd):
    with pytest.raises(SystemExit, match="-s PHOTO"):
        main(["--models-dir", str(tmp_path), *cmd])


@pytest.mark.parametrize("value", ["0", "a=b.jpg", "=b.jpg", "1="])
def test_bad_map_values(value):
    with pytest.raises(SystemExit):
        build_parser().parse_args(["swap", "-t", "x", "-o", "y", "--map", value])


def test_video_range_options():
    args = build_parser().parse_args(["swap", "-s", "a.jpg", "-t", "b.mp4", "-o", "c.mp4", "--start", "12.5"])
    assert args.start == 12.5
    assert args.max_seconds is None


@pytest.mark.models
def test_swap_image(real_config, data_dir, tmp_path):
    out = tmp_path / "out.png"
    code = main(
        [
            "--models-dir",
            str(real_config.models_path),
            "swap",
            "-s",
            str(data_dir / "pearl_earring.jpg"),
            "-t",
            str(data_dir / "mona_lisa.jpg"),
            "-o",
            str(out),
            "--quality",
            "fast",
        ]
    )
    assert code == 0
    assert out.stat().st_size > 0


@pytest.mark.models
def test_batch_skips_images_without_faces(real_config, data_dir, tmp_path, frame):
    inputs = tmp_path / "in"
    inputs.mkdir()
    (inputs / "face.jpg").write_bytes((data_dir / "mona_lisa.jpg").read_bytes())
    cv2.imwrite(str(inputs / "noise.png"), frame)
    code = main(
        [
            "--models-dir",
            str(real_config.models_path),
            "batch",
            "-s",
            str(data_dir / "pearl_earring.jpg"),
            "-i",
            str(inputs),
            "-o",
            str(tmp_path / "out"),
            "--quality",
            "fast",
        ]
    )
    assert code == 0
    assert [p.name for p in (tmp_path / "out").iterdir()] == ["face_faceswap.png"]


def test_faces_flag_selects_indices():
    argv = ["swap", "-s", "a.jpg", "-t", "b.jpg", "-o", "c.png", "--faces", "0, 2"]
    settings = _settings(build_parser().parse_args(argv))
    assert settings.target_mode == "selected"
    assert settings.selected == (0, 2)


def test_faces_flag_rejects_garbage():
    with pytest.raises(SystemExit):
        build_parser().parse_args(["swap", "-s", "a", "-t", "b", "-o", "c", "--faces", "left"])


def test_settings_from_flags():
    argv = ["swap", "-s", "a.jpg", "-t", "b.jpg", "-o", "c.png", "--det-size", "1024", "--keep-mouth"]
    settings = _settings(build_parser().parse_args(argv))
    assert settings.det_size == 1024
    assert settings.keep_mouth


@pytest.mark.models
def test_reference_only_swaps_that_person(real_config, data_dir, tmp_path):
    mona, pearl = cv2.imread(str(data_dir / "mona_lisa.jpg")), cv2.imread(str(data_dir / "pearl_earring.jpg"))
    group = tmp_path / "group.png"
    cv2.imwrite(str(group), np.hstack([mona, pearl]))
    out = tmp_path / "out.png"
    argv = [
        "--models-dir",
        str(real_config.models_path),
        "swap",
        "-s",
        str(data_dir / "mona_lisa.jpg"),
        "-t",
        str(group),
        "-o",
        str(out),
        "--quality",
        "fast",
        "--no-watermark",
        "--reference",
        str(data_dir / "pearl_earring.jpg"),
    ]
    assert main(argv) == 0
    result = cv2.imread(str(out))
    assert np.array_equal(result[:, :480], mona)  # left person untouched
    assert not np.array_equal(result[:, 480:], pearl)


@pytest.mark.models
def test_map_puts_a_different_person_on_each_face(real_config, data_dir, tmp_path):
    mona, pearl = cv2.imread(str(data_dir / "mona_lisa.jpg")), cv2.imread(str(data_dir / "pearl_earring.jpg"))
    group = tmp_path / "group.png"
    cv2.imwrite(str(group), np.hstack([mona, pearl]))
    out = tmp_path / "out.png"
    argv = [
        "--models-dir",
        str(real_config.models_path),
        "swap",
        "-t",
        str(group),
        "-o",
        str(out),
        "--quality",
        "fast",
        "--no-watermark",
        "--map",
        f"0={data_dir / 'pearl_earring.jpg'}",
        "--map",
        f"1={data_dir / 'mona_lisa.jpg'}",
    ]
    assert main(argv) == 0
    result = cv2.imread(str(out))
    assert not np.array_equal(result[:, :480], mona)
    assert not np.array_equal(result[:, 480:], pearl)


@pytest.mark.models
def test_video_to_gif(real_config, data_dir, tmp_path, has_ffmpeg):
    clip = tmp_path / "clip.mp4"
    writer = cv2.VideoWriter(str(clip), cv2.VideoWriter.fourcc(*"mp4v"), 25, (480, 480))
    for i in range(10):
        writer.write(np.roll(cv2.imread(str(data_dir / "mona_lisa.jpg")), i, axis=1))
    writer.release()
    out = tmp_path / "out.gif"
    argv = [
        "--models-dir",
        str(real_config.models_path),
        "swap",
        "-s",
        str(data_dir / "pearl_earring.jpg"),
        "-t",
        str(clip),
        "-o",
        str(out),
        "--quality",
        "fast",
    ]
    assert main(argv) == 0
    assert out.read_bytes()[:6] == b"GIF89a"


def test_models_list_json(tmp_path, capsys):
    assert main(["--models-dir", str(tmp_path), "models", "list", "--json"]) == 0
    items = json.loads(capsys.readouterr().out)
    swapper = next(i for i in items if i["key"] == "inswapper_128_fp16")
    assert swapper["required"] is True
    assert swapper["present"] is False


def test_doctor_json_reports_missing_models(tmp_path, capsys):
    assert main(["--models-dir", str(tmp_path), "doctor", "--json"]) == 1
    report = json.loads(capsys.readouterr().out)
    models = next(c for c in report["checks"] if c["check"] == "models")
    assert report["ok"] is False
    assert models["blocking"] is True


def test_config_shows_overrides(tmp_path, capsys, monkeypatch):
    monkeypatch.setenv("FACESWAP_VIDEO_QUALITY", "23")
    assert main(["--models-dir", str(tmp_path), "config", "--json"]) == 0
    values = json.loads(capsys.readouterr().out)
    assert values["video_quality"] == 23
    assert values["models_dir"] == str(tmp_path)


@pytest.mark.models
def test_batch_survives_an_oversized_image(real_config, data_dir, tmp_path, png_bomb):
    inputs = tmp_path / "in"
    inputs.mkdir()
    (inputs / "a.jpg").write_bytes((data_dir / "mona_lisa.jpg").read_bytes())
    (inputs / "bomb.png").write_bytes(png_bomb(30_000, 30_000))
    argv = [
        "--models-dir",
        str(real_config.models_path),
        "batch",
        "-s",
        str(data_dir / "pearl_earring.jpg"),
        "-i",
        str(inputs),
        "-o",
        str(tmp_path / "out"),
        "--quality",
        "fast",
    ]
    assert main(argv) == 0
    assert [p.name for p in (tmp_path / "out").iterdir()] == ["a_faceswap.png"]


@pytest.mark.models
def test_batch_skip_existing(real_config, data_dir, tmp_path, capsys):
    inputs = tmp_path / "in"
    inputs.mkdir()
    (inputs / "a.jpg").write_bytes((data_dir / "mona_lisa.jpg").read_bytes())
    argv = [
        "--models-dir",
        str(real_config.models_path),
        "batch",
        "-s",
        str(data_dir / "pearl_earring.jpg"),
        "-i",
        str(inputs),
        "-o",
        str(tmp_path / "out"),
        "--quality",
        "fast",
        "--skip-existing",
    ]
    assert main(argv) == 0
    out = tmp_path / "out" / "a_faceswap.png"
    first = out.stat().st_mtime_ns
    assert main(argv) == 0
    assert out.stat().st_mtime_ns == first
    assert "0 done, 1 already there" in capsys.readouterr().out


def test_unknown_model_is_a_clear_error(tmp_path):
    with pytest.raises(SystemExit, match="unknown model 'nope'"):
        main(["--models-dir", str(tmp_path), "models", "download", "nope"])
