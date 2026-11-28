import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from shotfind import index, scan


def make_shots(tmp_path):
    (tmp_path / "a.png").write_bytes(b"\x89PNG a")
    (tmp_path / "b.jpg").write_bytes(b"\xff\xd8 b")
    (tmp_path / "note.txt").write_text("不是图片")
    sub = tmp_path / "sub"
    sub.mkdir()
    (sub / "c.png").write_bytes(b"\x89PNG c")
    return tmp_path


def test_scan_indexes_only_images(tmp_path):
    make_shots(tmp_path)
    conn = index.connect(str(tmp_path / "s.db"))
    counts = scan.run(conn, dirs=[str(tmp_path)], extract=lambda path: "发票 " + os.path.basename(path))
    assert counts["seen"] == 3 and counts["written"] == 3
    assert index.stats(conn)["count"] == 3
    assert index.search(conn, "发票")
    conn.close()


def test_scan_skips_unchanged_and_force(tmp_path):
    make_shots(tmp_path)
    conn = index.connect(str(tmp_path / "s.db"))
    scan.run(conn, dirs=[str(tmp_path)], extract=lambda path: "第一遍")
    counts = scan.run(conn, dirs=[str(tmp_path)], extract=lambda path: "第二遍")
    assert counts["written"] == 0 and counts["unchanged"] == 3
    counts = scan.run(conn, dirs=[str(tmp_path)], force=True, extract=lambda path: "第三遍")
    assert counts["written"] == 3
    conn.close()
