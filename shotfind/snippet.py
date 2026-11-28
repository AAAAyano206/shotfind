"""给搜索结果截一段上下文。"""

from __future__ import annotations


def make_snippet(text: str, query: str, width: int = 64) -> str:
    text = " ".join((text or "").split())
    if not text:
        return ""
    needle = (query or "").strip()
    position = text.lower().find(needle.lower()) if needle else -1
    if position < 0:
        return text[:width] + ("…" if len(text) > width else "")
    half = max(0, (width - len(needle)) // 2)
    start = max(0, position - half)
    end = min(len(text), start + width)
    prefix = "…" if start > 0 else ""
    suffix = "…" if end < len(text) else ""
    return prefix + text[start:end] + suffix
