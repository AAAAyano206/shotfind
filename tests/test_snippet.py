import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from shotfind.snippet import make_snippet


def test_snippet_centers_match():
    text = "这是很长的一段文字，中间藏着发票号码 12345678，后面还有别的内容。"
    out = make_snippet(text, "12345678", 30)
    assert "12345678" in out


def test_snippet_empty_and_miss():
    assert make_snippet("", "x") == ""
    assert make_snippet("abc", "zzz", 2) == "ab…"
