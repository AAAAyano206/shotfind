"""SQLite 索引：路径、时间、OCR 文本 + FTS5 trigram。"""

from __future__ import annotations

import datetime as dt
import os
import sqlite3
from typing import Dict, List, Optional, Tuple

SCHEMA = """
CREATE TABLE IF NOT EXISTS shots (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    path TEXT NOT NULL UNIQUE,
    name TEXT NOT NULL DEFAULT '',
    size INTEGER NOT NULL DEFAULT 0,
    mtime REAL NOT NULL DEFAULT 0,
    text TEXT NOT NULL DEFAULT '',
    engine TEXT NOT NULL DEFAULT '',
    indexed_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_shots_mtime ON shots(mtime DESC);
"""

FTS_SCHEMA = """
CREATE VIRTUAL TABLE IF NOT EXISTS shots_fts USING fts5(
    name, text, content='shots', content_rowid='id', tokenize='trigram'
);
CREATE TRIGGER IF NOT EXISTS shots_ai AFTER INSERT ON shots BEGIN
    INSERT INTO shots_fts(rowid, name, text) VALUES (new.id, new.name, new.text);
END;
CREATE TRIGGER IF NOT EXISTS shots_ad AFTER DELETE ON shots BEGIN
    INSERT INTO shots_fts(shots_fts, rowid, name, text) VALUES ('delete', old.id, old.name, old.text);
END;
CREATE TRIGGER IF NOT EXISTS shots_au AFTER UPDATE ON shots BEGIN
    INSERT INTO shots_fts(shots_fts, rowid, name, text) VALUES ('delete', old.id, old.name, old.text);
    INSERT INTO shots_fts(rowid, name, text) VALUES (new.id, new.name, new.text);
END;
"""


class IndexError_(RuntimeError):
    """索引相关的错误。"""


def default_db() -> str:
    return os.path.join(os.path.expanduser("~"), ".shotfind", "index.db")


def now_iso() -> str:
    return dt.datetime.now().replace(microsecond=0).isoformat(sep=" ")


def connect(path: Optional[str] = None) -> sqlite3.Connection:
    target = path or default_db()
    parent = os.path.dirname(os.path.abspath(target))
    if parent:
        os.makedirs(parent, exist_ok=True)
    conn = sqlite3.connect(target)
    conn.row_factory = sqlite3.Row
    conn.executescript(SCHEMA)
    try:
        conn.executescript(FTS_SCHEMA)
    except sqlite3.OperationalError:
        pass
    conn.commit()
    return conn


def has_fts(conn: sqlite3.Connection) -> bool:
    return conn.execute("SELECT name FROM sqlite_master WHERE name = 'shots_fts'").fetchone() is not None


def upsert(
    conn: sqlite3.Connection,
    path: str,
    name: str,
    size: int,
    mtime: float,
    text: str,
    engine: str,
) -> Tuple[int, bool]:
    """按路径写入/更新；内容没变就跳过。返回 (id, 是否写入)。"""
    row = conn.execute(
        "SELECT id, size, mtime, text FROM shots WHERE path = ?", (path,)
    ).fetchone()
    stamp = now_iso()
    if row:
        if int(row["size"]) == int(size) and abs(float(row["mtime"]) - float(mtime)) < 1e-6 \
                and (row["text"] or "") == (text or ""):
            return int(row["id"]), False
        conn.execute(
            "UPDATE shots SET name=?, size=?, mtime=?, text=?, engine=?, indexed_at=? WHERE id=?",
            (name, int(size), float(mtime), text or "", engine, stamp, row["id"]),
        )
        conn.commit()
        return int(row["id"]), True
    cur = conn.execute(
        "INSERT INTO shots (path, name, size, mtime, text, engine, indexed_at) "
        "VALUES (?, ?, ?, ?, ?, ?, ?)",
        (path, name, int(size), float(mtime), text or "", engine, stamp),
    )
    conn.commit()
    return int(cur.lastrowid or 0), True


def get(conn: sqlite3.Connection, shot_id: int) -> Optional[sqlite3.Row]:
    return conn.execute("SELECT * FROM shots WHERE id = ?", (int(shot_id),)).fetchone()


def _like_rows(conn, query, since, before, folder, limit):
    clauses = ["(text LIKE ? OR name LIKE ?)"]
    args: List[object] = ["%%%s%%" % query, "%%%s%%" % query]
    if since is not None:
        clauses.append("mtime >= ?")
        args.append(since)
    if before is not None:
        clauses.append("mtime <= ?")
        args.append(before)
    if folder:
        clauses.append("path LIKE ?")
        args.append("%" + folder + "%")
    sql = "SELECT * FROM shots WHERE %s ORDER BY mtime DESC LIMIT ?" % " AND ".join(clauses)
    args.append(int(limit))
    return list(conn.execute(sql, args))


def search(
    conn: sqlite3.Connection,
    query: str,
    limit: int = 30,
    since: Optional[float] = None,
    before: Optional[float] = None,
    folder: Optional[str] = None,
) -> List[sqlite3.Row]:
    query = (query or "").strip()
    if not query:
        return []
    if has_fts(conn) and len(query) >= 3:
        try:
            sql = (
                "SELECT s.* FROM shots_fts f JOIN shots s ON s.id = f.rowid "
                "WHERE shots_fts MATCH ?"
            )
            args: List[object] = ['"%s"' % query.replace('"', '""')]
            if since is not None:
                sql += " AND s.mtime >= ?"
                args.append(since)
            if before is not None:
                sql += " AND s.mtime <= ?"
                args.append(before)
            if folder:
                sql += " AND s.path LIKE ?"
                args.append("%" + folder + "%")
            sql += " ORDER BY s.mtime DESC LIMIT ?"
            args.append(int(limit))
            rows = list(conn.execute(sql, args))
            if rows:
                return rows
        except sqlite3.OperationalError:
            pass
    return _like_rows(conn, query, since, before, folder, limit)


def stats(conn: sqlite3.Connection) -> Dict[str, int]:
    row = conn.execute(
        "SELECT COUNT(*) AS n, COALESCE(SUM(LENGTH(text)), 0) AS chars, "
        "COALESCE(SUM(size), 0) AS bytes, COALESCE(SUM(CASE WHEN text != '' THEN 1 ELSE 0 END), 0) AS with_text "
        "FROM shots"
    ).fetchone()
    return {
        "count": int(row["n"]),
        "chars": int(row["chars"]),
        "bytes": int(row["bytes"]),
        "with_text": int(row["with_text"]),
    }


def prune(conn: sqlite3.Connection) -> int:
    """删掉源文件已经不在的记录。"""
    gone = [row["id"] for row in conn.execute("SELECT id, path FROM shots") if not os.path.exists(row["path"])]
    for shot_id in gone:
        conn.execute("DELETE FROM shots WHERE id = ?", (shot_id,))
    conn.commit()
    return len(gone)
