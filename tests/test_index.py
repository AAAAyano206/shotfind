import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from shotfind import index


def test_upsert_and_noop(tmp_path):
    conn = index.connect(str(tmp_path / "s.db"))
    first, written = index.upsert(conn, "/tmp/a.png", "a.png", 10, 100.0, "发票 123", "vision")
    assert written
    second, written2 = index.upsert(conn, "/tmp/a.png", "a.png", 10, 100.0, "发票 123", "vision")
    assert second == first and not written2
    third, written3 = index.upsert(conn, "/tmp/a.png", "a.png", 11, 101.0, "发票 456", "vision")
    assert third == first and written3
    assert "456" in index.get(conn, first)["text"]
    conn.close()


def test_search_chinese_and_english(tmp_path):
    conn = index.connect(str(tmp_path / "s.db"))
    index.upsert(conn, "/tmp/a.png", "invoice.png", 1, 100.0, "星巴克拿铁 28 元的发票", "vision")
    index.upsert(conn, "/tmp/b.png", "code.png", 1, 200.0, "Traceback KeyError in parser", "vision")
    assert index.search(conn, "星巴克")[0]["name"] == "invoice.png"
    assert index.search(conn, "KeyError")[0]["name"] == "code.png"
    assert index.search(conn, "没有") == []
    conn.close()


def test_time_filters_and_folder(tmp_path):
    conn = index.connect(str(tmp_path / "s.db"))
    index.upsert(conn, "/tmp/old/a.png", "a.png", 1, 1000.0, "hello old", "vision")
    index.upsert(conn, "/tmp/new/b.png", "b.png", 1, 5000.0, "hello new", "vision")
    assert [r["name"] for r in index.search(conn, "hello", since=4000.0)] == ["b.png"]
    assert [r["name"] for r in index.search(conn, "hello", before=2000.0)] == ["a.png"]
    assert [r["name"] for r in index.search(conn, "hello", folder="/new/")] == ["b.png"]
    conn.close()


def test_stats_and_prune(tmp_path):
    conn = index.connect(str(tmp_path / "s.db"))
    real = tmp_path / "real.png"
    real.write_bytes(b"x")
    index.upsert(conn, str(real), "real.png", 1, 1.0, "abc", "vision")
    index.upsert(conn, str(tmp_path / "gone.png"), "gone.png", 1, 1.0, "", "")
    data = index.stats(conn)
    assert data["count"] == 2 and data["with_text"] == 1
    assert index.prune(conn) == 1
    assert index.stats(conn)["count"] == 1
    conn.close()
