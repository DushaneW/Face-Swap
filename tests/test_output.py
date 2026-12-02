from faceswap.cli.output import Bar, table


def test_bar_logs_every_ten_percent_when_not_a_terminal(capsys):
    bar = Bar("render")
    for i in range(101):
        bar.update(i / 100)
    lines = [line for line in capsys.readouterr().out.splitlines() if line.startswith("render")]
    assert len(lines) == 11
    assert lines[-1].endswith("100%")


def test_eta(monkeypatch):
    bar = Bar("x")
    monkeypatch.setattr(bar, "start", bar.start - 30)  # 30 s in
    assert bar.eta(0.5) == "0:30"
    assert bar.eta(0.25) == "1:30"
    assert bar.eta(0.01) == ""


def test_download_text_is_shown(capsys):
    Bar("model").progress(0.5, "codeformer.onnx 180/360 MB")
    assert "180/360 MB" in capsys.readouterr().out


def test_table_aligns_columns(capsys):
    table(["a", "long header"], [["x", "1"], ["yyyy", "2"]])
    rows = capsys.readouterr().out.splitlines()
    assert rows[1].index("1") == rows[0].index("long header")
