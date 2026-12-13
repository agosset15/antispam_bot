"""Per-member counters (clean messages, spam strikes) in SQLite, and the admin cache.

SQLite so a restart keeps who is trusted and who is one strike from a ban; the
file lives at ANTISPAM_DB — put it on a volume in Docker.
"""
from __future__ import annotations

import sqlite3
import time
from pathlib import Path

from aiogram import Bot

CLEAN = "clean"
STRIKES = "strikes"

_db: sqlite3.Connection | None = None
_admin_ttl = 300
_admins: dict[int, tuple[float, set[int]]] = {}


def connect(path: str, admin_cache_ttl: int = 300) -> None:
    global _db, _admin_ttl
    _admin_ttl = admin_cache_ttl
    if path != ":memory:":
        Path(path).parent.mkdir(parents=True, exist_ok=True)
    _db = sqlite3.connect(path)
    _db.execute("""CREATE TABLE IF NOT EXISTS counters (
        chat_id INTEGER, user_id INTEGER, kind TEXT, value INTEGER, expires_at REAL,
        PRIMARY KEY (chat_id, user_id, kind))""")
    _db.commit()


def close() -> None:
    global _db
    if _db is not None:
        _db.close()
        _db = None


def _conn() -> sqlite3.Connection:
    assert _db is not None, "storage.connect() not called"
    return _db


def get(chat_id: int, user_id: int, kind: str) -> int:
    row = _conn().execute(
        "SELECT value FROM counters WHERE chat_id=? AND user_id=? AND kind=? AND expires_at>?",
        (chat_id, user_id, kind, time.time())).fetchone()
    return row[0] if row else 0


def incr(chat_id: int, user_id: int, kind: str, ttl: int) -> int:
    """+1, restarting from zero once expired; the TTL is renewed on every hit."""
    value = get(chat_id, user_id, kind) + 1
    _conn().execute("INSERT OR REPLACE INTO counters VALUES (?, ?, ?, ?, ?)",
                    (chat_id, user_id, kind, value, time.time() + ttl))
    _conn().commit()
    return value


def forget(chat_id: int, user_id: int) -> None:
    _conn().execute("DELETE FROM counters WHERE chat_id=? AND user_id=?", (chat_id, user_id))
    _conn().commit()


async def is_admin(bot: Bot, chat_id: int, user_id: int) -> bool:
    cached = _admins.get(chat_id)
    if cached is None or cached[0] < time.monotonic():
        members = await bot.get_chat_administrators(chat_id)
        cached = (time.monotonic() + _admin_ttl, {m.user.id for m in members})
        _admins[chat_id] = cached
    return user_id in cached[1]
