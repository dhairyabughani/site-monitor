"""SQLite storage layer (a new connection per call keeps it thread-safe)."""
import sqlite3
import time
from contextlib import contextmanager

SCHEMA = """
CREATE TABLE IF NOT EXISTS sites (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    name        TEXT NOT NULL,
    url         TEXT NOT NULL UNIQUE,
    created_at  REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS checks (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    site_id      INTEGER NOT NULL REFERENCES sites(id) ON DELETE CASCADE,
    checked_at   REAL NOT NULL,
    status_code  INTEGER,
    response_ms  REAL,
    is_up        INTEGER NOT NULL,
    error        TEXT
);
CREATE INDEX IF NOT EXISTS idx_checks_site_time ON checks(site_id, checked_at);
"""


@contextmanager
def connect(db_path):
    conn = sqlite3.connect(db_path, timeout=10)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def init_db(db_path):
    with connect(db_path) as conn:
        conn.executescript(SCHEMA)


def add_site(db_path, name, url):
    """Insert a site and return its id. Raises sqlite3.IntegrityError on duplicate URL."""
    with connect(db_path) as conn:
        cur = conn.execute(
            "INSERT INTO sites (name, url, created_at) VALUES (?, ?, ?)",
            (name, url, time.time()))
        return cur.lastrowid


def list_sites(db_path):
    with connect(db_path) as conn:
        return [dict(r) for r in conn.execute("SELECT * FROM sites ORDER BY id")]


def get_site(db_path, site_id):
    with connect(db_path) as conn:
        row = conn.execute("SELECT * FROM sites WHERE id = ?", (site_id,)).fetchone()
        return dict(row) if row else None


def delete_site(db_path, site_id):
    with connect(db_path) as conn:
        cur = conn.execute("DELETE FROM sites WHERE id = ?", (site_id,))
        return cur.rowcount > 0


def record_check(db_path, site_id, result):
    with connect(db_path) as conn:
        conn.execute(
            "INSERT INTO checks (site_id, checked_at, status_code, response_ms, is_up, error) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (site_id, time.time(), result.get("status_code"), result.get("response_ms"),
             1 if result["is_up"] else 0, result.get("error")))


def history(db_path, site_id, limit=50):
    """Most recent checks, returned oldest-first so charts read left to right."""
    with connect(db_path) as conn:
        rows = conn.execute(
            "SELECT checked_at, status_code, response_ms, is_up, error FROM checks "
            "WHERE site_id = ? ORDER BY checked_at DESC, id DESC LIMIT ?",
            (site_id, limit)).fetchall()
    return [dict(r) for r in reversed(rows)]


def stats(db_path, site_id, window_seconds=24 * 3600):
    """Uptime %, average response time and latest result inside a time window."""
    since = time.time() - window_seconds
    with connect(db_path) as conn:
        agg = conn.execute(
            "SELECT COUNT(*) AS total, SUM(is_up) AS up, AVG(CASE WHEN is_up = 1 THEN response_ms END) AS avg_ms "
            "FROM checks WHERE site_id = ? AND checked_at >= ?", (site_id, since)).fetchone()
        last = conn.execute(
            "SELECT is_up, status_code, response_ms, checked_at, error FROM checks "
            "WHERE site_id = ? ORDER BY checked_at DESC, id DESC LIMIT 1", (site_id,)).fetchone()

    total = agg["total"] or 0
    up = agg["up"] or 0
    return {
        "checks_24h": total,
        "uptime_pct": round(100.0 * up / total, 2) if total else None,
        "avg_response_ms": round(agg["avg_ms"], 1) if agg["avg_ms"] is not None else None,
        "last": dict(last) if last else None,
    }
