import pytest

from faceswap import __version__
from faceswap.cli.main import build_parser, main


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


@pytest.mark.parametrize("cmd", [["swap", "-t", "x", "-o", "y"], ["batch", "-s", "a"]])
def test_required_arguments(cmd):
    with pytest.raises(SystemExit):
        build_parser().parse_args(cmd)
