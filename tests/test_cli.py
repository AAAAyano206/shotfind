import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from shotfind import index, scan
from shotfind.cli import main


def prepare(tmp_path, monkeypatch):
    (tmp_path / "shot.png").write_bytes(b"\x89PNG fake")
    db = str(tmp_path / "s.db")
    monkeypatch.setattr(scan.ocr, "available", lambda: True)
    monkeypatch.setattr(scan.ocr, "extract_text", lambda path: "星巴克 拿铁 28.00\n发票号码 01234567")
    assert main(["scan", str(tmp_path), "--db", db]) == 0
    return db


def test_scan_search_show(tmp_path, monkeypatch, capsys):
    db = prepare(tmp_path, monkeypatch)
    capsys.readouterr()
    assert main(["search", "拿铁", "--db", db, "--no-color"]) == 0
    out = capsys.readouterr().out
    assert "shot.png" in out and "拿铁" in out
    assert main(["show", "1", "--db", db]) == 0
    assert "01234567" in capsys.readouterr().out


def test_search_miss_and_stats(tmp_path, monkeypatch, capsys):
    db = prepare(tmp_path, monkeypatch)
    capsys.readouterr()
    assert main(["search", "不存在的东西", "--db", db]) == 1
    capsys.readouterr()
    assert main(["stats", "--db", db]) == 0
    assert "1 张截图" in capsys.readouterr().out


def test_scan_no_ocr_marks_filename(tmp_path, monkeypatch, capsys):
    (tmp_path / "only-name.png").write_bytes(b"x")
    db = str(tmp_path / "s.db")
    monkeypatch.setattr(scan.ocr, "available", lambda: False)
    assert main(["scan", str(tmp_path), "--db", db]) == 0
    capsys.readouterr()
    assert main(["search", "only-name", "--db", db]) == 0
    assert "only-name" in capsys.readouterr().out


def test_prune_and_bad_time(tmp_path, monkeypatch, capsys):
    db = prepare(tmp_path, monkeypatch)
    capsys.readouterr()
    assert main(["prune", "--db", db]) == 0
    capsys.readouterr()
    assert main(["search", "拿铁", "--db", db, "--since", "不是时间"]) == 2
    assert "时间" in capsys.readouterr().err


def test_version(capsys):
    try:
        main(["--version"])
    except SystemExit:
        pass
