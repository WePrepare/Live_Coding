"""A student's live-coding practice, kept with their account rather than in one browser.

The shell's coding page kept each student's progress (solved, attempted, saved for later) and every
problem's draft in localStorage, so a student who changed laptop started again (e2e 2026-12-20, finding
25). The page now writes the same keys here, per signed-in student, and reads them back when it opens.
The values are what the page wrote; this module stores them and does not read them.

One small table in SQLite, created on first use: M07 holds no other data of its own, so there is no
schema to migrate yet. `M07_PRACTICE_DB` moves the file.
"""

from __future__ import annotations

import os
import re
import sqlite3
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

#: The keys the page uses: "progress", a draft per problem and language, the editor theme.
KEY = re.compile(r"^[A-Za-z0-9:._-]{1,160}$")
#: A draft is at most 20,000 characters (the editor's own limit); progress is far smaller.
MAX_VALUE = 64 * 1024
#: Problems times languages, with room to spare; a page that writes more is not this page.
MAX_KEYS = 600

_lock = threading.Lock()


class Full(Exception):
    """This student already keeps MAX_KEYS things here."""


def db_path() -> Path:
    return Path(os.getenv("M07_PRACTICE_DB") or ROOT / "practice_state.db")


def _connect() -> sqlite3.Connection:
    path = db_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(path, timeout=10)
    con.execute("PRAGMA journal_mode=WAL")
    con.execute(
        "CREATE TABLE IF NOT EXISTS practice_state ("
        " candidate_id TEXT NOT NULL, key TEXT NOT NULL, value TEXT NOT NULL, updated_at REAL NOT NULL,"
        " PRIMARY KEY (candidate_id, key))"
    )
    return con


def read_all(candidate_id: str) -> dict[str, str]:
    with _lock, _connect() as con:
        rows = con.execute(
            "SELECT key, value FROM practice_state WHERE candidate_id = ?", (candidate_id,)
        ).fetchall()
    return {key: value for key, value in rows}


def write(candidate_id: str, key: str, value: str) -> None:
    with _lock, _connect() as con:
        known = con.execute(
            "SELECT 1 FROM practice_state WHERE candidate_id = ? AND key = ?", (candidate_id, key)
        ).fetchone()
        if not known:
            (count,) = con.execute(
                "SELECT COUNT(*) FROM practice_state WHERE candidate_id = ?", (candidate_id,)
            ).fetchone()
            if count >= MAX_KEYS:
                raise Full(key)
        con.execute(
            "INSERT INTO practice_state (candidate_id, key, value, updated_at) VALUES (?, ?, ?, ?)"
            " ON CONFLICT (candidate_id, key) DO UPDATE SET value = excluded.value, updated_at = excluded.updated_at",
            (candidate_id, key, value, time.time()),
        )


def erase(candidate_id: str) -> int:
    """Everything kept for this student; how many entries went."""
    with _lock, _connect() as con:
        return con.execute("DELETE FROM practice_state WHERE candidate_id = ?", (candidate_id,)).rowcount
