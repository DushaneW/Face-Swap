from faceswap.cli.output import Bar, table


def test_bar_logs_every_ten_percent_when_not_a_terminal(capsys):
    bar = Bar("render")
    for i in range(101):
        bar.update(i / 100)
    lines = [line for line in capsys.readouterr().out.splitlines() if line.startswith("render")]
    assert len(lines) == 11
    assert lines[-1].endswith("100%")


def test_table_aligns_columns(capsys):
    table(["a", "long header"], [["x", "1"], ["yyyy", "2"]])
    rows = capsys.readouterr().out.splitlines()
    assert rows[1].index("1") == rows[0].index("long header")
