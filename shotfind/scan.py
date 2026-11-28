"""扫截图目录：找图片、比 mtime、调 OCR、写索引。"""

from __future__ import annotations

import os
from typing import Callable, Dict, Iterable, List, Optional

from . import index, ocr

IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".heic", ".webp", ".tiff", ".bmp", ".gif"}
DEFAULT_DIRS = ("Desktop", "Downloads", "Pictures", "Pictures/Screenshots")
MAX_BYTES = 20 * 1024 * 1024


def default_dirs() -> List[str]:
    home = os.path.expanduser("~")
    dirs = [os.path.join(home, part) for part in DEFAULT_DIRS]
    return [path for path in dirs if os.path.isdir(path)]


def iter_images(
    dirs: Iterable[str],
    since: Optional[float] = None,
    max_bytes: int = MAX_BYTES,
) -> Iterable[str]:
    for root_dir in dirs:
        if not os.path.isdir(root_dir):
            continue
        for root, dirnames, filenames in os.walk(root_dir):
            dirnames[:] = [d for d in dirnames if not d.startswith(".")]
            for filename in sorted(filenames):
                if filename.startswith("."):
                    continue
                if os.path.splitext(filename)[1].lower() not in IMAGE_EXTS:
                    continue
                path = os.path.join(root, filename)
                try:
                    stat = os.stat(path)
                except OSError:
                    continue
                if since is not None and stat.st_mtime < since:
                    continue
                if stat.st_size > max_bytes:
                    continue
                yield path


def run(
    conn,
    dirs: Optional[List[str]] = None,
    since: Optional[float] = None,
    use_ocr: bool = True,
    force: bool = False,
    max_bytes: int = MAX_BYTES,
    extract: Optional[Callable[[str], Optional[str]]] = None,
    progress: Optional[Callable[[str, str], None]] = None,
) -> Dict[str, int]:
    targets = list(dirs) if dirs else default_dirs()
    extractor = extract or ocr.extract_text
    can_ocr = use_ocr and (extract is not None or ocr.available())
    counts = {"seen": 0, "written": 0, "unchanged": 0, "no_text": 0, "failed": 0}
    for path in iter_images(targets, since=since, max_bytes=max_bytes):
        counts["seen"] += 1
        name = os.path.basename(path)
        try:
            stat = os.stat(path)
        except OSError:
            continue
        if force:
            conn.execute("DELETE FROM shots WHERE path = ?", (path,))
        row = conn.execute("SELECT size, mtime FROM shots WHERE path = ?", (path,)).fetchone()
        if row and not force and int(row["size"]) == int(stat.st_size) \
                and abs(float(row["mtime"]) - float(stat.st_mtime)) < 1e-6:
            counts["unchanged"] += 1
            continue
        text = ""
        engine = ""
        if can_ocr:
            try:
                text = extractor(path) or ""
                engine = "vision" if text else "vision-empty"
            except ocr.OcrError:
                counts["failed"] += 1
                engine = "vision-error"
            except Exception:
                counts["failed"] += 1
                engine = "vision-error"
        _, written = index.upsert(
            conn, path, name, int(stat.st_size), float(stat.st_mtime), text, engine
        )
        if written:
            counts["written"] += 1
            if not text:
                counts["no_text"] += 1
        else:
            counts["unchanged"] += 1
        if progress:
            progress(path, text)
    return counts
