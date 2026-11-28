"""shotfind 命令行。"""

from __future__ import annotations

import argparse
import datetime as dt
import os
import subprocess
import sys
from typing import List, Optional

from . import __version__, index, ocr, scan
from .snippet import make_snippet


class ShotError(RuntimeError):
    """命令行可预期的错误。"""


def _paint(text: str, code: str, enabled: bool) -> str:
    return "\033[%sm%s\033[0m" % (code, text) if enabled else text


def _color_enabled(no_color: bool) -> bool:
    if no_color or os.environ.get("NO_COLOR"):
        return False
    return sys.stdout.isatty()


def _parse_time(value: str, end: bool = False) -> float:
    """支持 2026-11-01、2026-11-01 12:30、7d / 30d 这种。"""
    value = value.strip()
    if value.endswith("d") and value[:-1].isdigit():
        days = int(value[:-1])
        return (dt.datetime.now() - dt.timedelta(days=days)).timestamp()
    formats = ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%d")
    for fmt in formats:
        try:
            parsed = dt.datetime.strptime(value, fmt)
            if fmt == "%Y-%m-%d" and end:
                parsed = parsed + dt.timedelta(days=1)
            return parsed.timestamp()
        except ValueError:
            continue
    raise ShotError("看不懂的时间：%s（可以写 2026-11-01 或 7d）" % value)


def _fmt_time(stamp: float) -> str:
    return dt.datetime.fromtimestamp(stamp).strftime("%Y-%m-%d %H:%M")


def cmd_scan(args) -> int:
    conn = index.connect(args.db)
    since = _parse_time(args.since) if args.since else None
    if args.no_ocr and ocr.available():
        print("按 --no-ocr 跳过识别，只记文件名。", file=sys.stderr)
    if not ocr.available():
        print("没装 pyobjc-framework-Vision，只会索引文件名。想识别文字：pip install 'shotfind[ocr]'",
              file=sys.stderr)

    def progress(path: str, text: str) -> None:
        mark = "+" if text else "-"
        if text:
            print("  %s %s  %s" % (mark, os.path.basename(path), make_snippet(text, "", 46)))
        else:
            print("  %s %s" % (mark, os.path.basename(path)))

    counts = scan.run(
        conn,
        dirs=args.dirs or None,
        since=since,
        use_ocr=not args.no_ocr,
        force=args.force,
        max_bytes=args.max_size * 1024 * 1024,
        progress=progress if args.verbose else None,
    )
    print("扫完啦：看到 %d 张，写入 %d，跳过未变 %d，没文字 %d，失败 %d"
          % (counts["seen"], counts["written"], counts["unchanged"], counts["no_text"], counts["failed"]))
    conn.close()
    return 0


def cmd_search(args) -> int:
    conn = index.connect(args.db)
    query = " ".join(args.query).strip()
    since = _parse_time(args.since) if args.since else None
    before = _parse_time(args.before, end=True) if args.before else None
    rows = index.search(conn, query, args.limit, since, before, args.dir)
    color = _color_enabled(args.no_color)
    if not rows:
        print("没搜到「%s」。" % query)
        return 1
    for row in rows:
        head = "%4d  %s  " % (row["id"], _fmt_time(float(row["mtime"])))
        name = os.path.basename(row["path"])
        if row["text"]:
            print(head + _paint(name, "1", color))
            print("      " + _paint(make_snippet(row["text"], query, 70), "2", color))
        else:
            print(head + name + "  " + _paint("(没有文字)", "2", color))
    conn.close()
    return 0


def cmd_show(args) -> int:
    conn = index.connect(args.db)
    row = index.get(conn, args.id)
    if not row:
        raise ShotError("没有 #%s 这条记录" % args.id)
    print("路径    %s" % row["path"])
    print("时间    %s" % _fmt_time(float(row["mtime"])))
    print("引擎    %s" % (row["engine"] or "-"))
    print("-" * 60)
    print(row["text"] or "（这张没有识别到文字）")
    conn.close()
    return 0


def cmd_open(args) -> int:
    conn = index.connect(args.db)
    row = index.get(conn, args.id)
    if not row:
        raise ShotError("没有 #%s 这条记录" % args.id)
    if not os.path.exists(row["path"]):
        raise ShotError("文件不在了：%s" % row["path"])
    subprocess.run(["open", row["path"]], check=False)
    print("打开了 %s" % os.path.basename(row["path"]))
    conn.close()
    return 0


def cmd_stats(args) -> int:
    conn = index.connect(args.db)
    data = index.stats(conn)
    print("🔍 %d 张截图 · 有文字 %d 张 · %d 字 · 索引 %.1f MB"
          % (data["count"], data["with_text"], data["chars"], data["bytes"] / 1024.0 / 1024.0))
    print("ocr 可用：%s" % ("是" if ocr.available() else "否（pip install 'shotfind[ocr]'）"))
    print("数据库：%s" % (args.db or index.default_db()))
    conn.close()
    return 0


def cmd_prune(args) -> int:
    conn = index.connect(args.db)
    removed = index.prune(conn)
    print("清掉了 %d 条文件已经不见的记录" % removed)
    conn.close()
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="shotfind", description="把截图里的文字搜出来。")
    parser.add_argument("--version", action="version", version="shotfind %s" % __version__)
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--db", default=argparse.SUPPRESS, help="索引路径（默认 ~/.shotfind/index.db）")
    common.add_argument("--no-color", action="store_true", default=argparse.SUPPRESS, help="不要颜色")
    parser.add_argument("--db", dest="db", default=argparse.SUPPRESS, help=argparse.SUPPRESS)
    parser.add_argument("--no-color", dest="no_color", action="store_true", default=argparse.SUPPRESS,
                        help=argparse.SUPPRESS)
    sub = parser.add_subparsers(dest="command")

    p = sub.add_parser("scan", parents=[common], help="扫截图目录并建索引")
    p.add_argument("dirs", nargs="*", help="目录（默认 Desktop / Downloads / Pictures / Pictures/Screenshots）")
    p.add_argument("--since", help="只扫这段时间之后改过的，如 7d 或 2026-11-01")
    p.add_argument("--no-ocr", action="store_true", help="不识别文字，只记文件名")
    p.add_argument("--force", action="store_true", help="强制重新识别")
    p.add_argument("--max-size", type=float, default=20.0, help="单张上限（MB）")
    p.add_argument("-v", "--verbose", action="store_true", help="打印每张的处理情况")
    p.set_defaults(func=cmd_scan)

    p = sub.add_parser("search", parents=[common], aliases=["find"], help="搜文字")
    p.add_argument("query", nargs="+")
    p.add_argument("-n", "--limit", type=int, default=20)
    p.add_argument("--since", help="时间下界，如 2026-11-01 或 7d")
    p.add_argument("--before", help="时间上界")
    p.add_argument("--dir", help="只看路径里包含这个字符串的")
    p.set_defaults(func=cmd_search)

    p = sub.add_parser("show", parents=[common], help="看某张的全文")
    p.add_argument("id", type=int)
    p.set_defaults(func=cmd_show)

    p = sub.add_parser("open", parents=[common], help="在预览里打开")
    p.add_argument("id", type=int)
    p.set_defaults(func=cmd_open)

    p = sub.add_parser("stats", parents=[common], help="统计")
    p.set_defaults(func=cmd_stats)

    p = sub.add_parser("prune", parents=[common], help="清掉文件已删除的记录")
    p.set_defaults(func=cmd_prune)
    return parser


def main(argv: Optional[List[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if not hasattr(args, "db"):
        args.db = None
    if not hasattr(args, "no_color"):
        args.no_color = False
    if not getattr(args, "command", None):
        parser.print_help()
        return 0
    try:
        return int(args.func(args) or 0)
    except (ShotError, index.IndexError_) as exc:
        print("出错：%s" % exc, file=sys.stderr)
        return 2
    except ocr.OcrError as exc:
        print("OCR 出错：%s" % exc, file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
