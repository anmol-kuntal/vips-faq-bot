"""SQLite storage for aggregate metrics and anonymous conversation ratings."""
import sqlite3
from contextlib import contextmanager
from hashlib import sha256
from pathlib import Path
from secrets import token_urlsafe
from contextvars import ContextVar
from dataclasses import dataclass
from threading import Lock
from time import time

from event_log import event


@dataclass
class Usage:
    local: bool = False
    calls: int = 0
    topic: str | None = None
    outcome: str | None = None


# A request's sync FastAPI worker gets a copy of the context, sharing this object.
usage: ContextVar[Usage | None] = ContextVar("usage", default=None)


SCHEMA = """
CREATE TABLE IF NOT EXISTS totals (
    id INTEGER PRIMARY KEY CHECK(id = 1),
    started INTEGER NOT NULL,
    requests INTEGER DEFAULT 0, duration_ms REAL DEFAULT 0,
    server_errors INTEGER DEFAULT 0, client_errors INTEGER DEFAULT 0,
    limited INTEGER DEFAULT 0, cache_hits INTEGER DEFAULT 0, lookups INTEGER DEFAULT 0,
    local INTEGER DEFAULT 0, gemini_calls INTEGER DEFAULT 0, gemini_requests INTEGER DEFAULT 0,
    helpful INTEGER DEFAULT 0, unhelpful INTEGER DEFAULT 0
);
CREATE TABLE IF NOT EXISTS coverage (
    topic TEXT PRIMARY KEY, replies INTEGER NOT NULL,
    unanswered INTEGER NOT NULL, uncertain INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS traffic (
    bucket INTEGER PRIMARY KEY, requests INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS pending (
    digest BLOB PRIMARY KEY, expires REAL NOT NULL
);
CREATE INDEX IF NOT EXISTS pending_expiry ON pending(expires);
"""


def digest(token):
    return sha256(token.encode()).digest()


class Metrics:
    def __init__(self, clock=time, *, path=":memory:"):
        self.clock = clock
        self.path = path
        self.lock = Lock()
        self.memory = None
        self.initialized = False
        try:
            with self._connection():
                pass
        except sqlite3.Error:
            # Keep chat available and retry the same storage on the next operation.
            event("metrics_initialization_failed")

    @contextmanager
    def _connection(self):
        with self.lock:
            if not self.initialized:
                if self.path == ":memory:":
                    if self.memory is None:
                        self.memory = sqlite3.connect(self.path, check_same_thread=False)
                else:
                    try:
                        Path(self.path).parent.mkdir(parents=True, exist_ok=True)
                    except OSError as exc:
                        raise sqlite3.OperationalError("Metrics directory unavailable") from exc
            if self.memory is not None:
                db = self.memory
            elif self.initialized:
                # Do not create an empty replacement if the mounted database disappears.
                uri = Path(self.path).absolute().as_uri() + "?mode=rw"
                db = sqlite3.connect(uri, uri=True, timeout=2)
            else:
                db = sqlite3.connect(self.path, timeout=2)
            try:
                db.row_factory = sqlite3.Row
                if not self.initialized:
                    with db:
                        db.execute("PRAGMA journal_mode=WAL")
                        db.executescript(SCHEMA)
                        db.execute("INSERT OR IGNORE INTO totals(id, started) VALUES(1, ?)",
                                   (int(self.clock()),))
                        db.execute("DELETE FROM pending WHERE expires <= ?", (self.clock(),))
                    self.initialized = True
                with db:
                    yield db
            finally:
                if self.memory is None:
                    db.close()

    def conversation_token(self, previous=None):
        with self._connection() as db:
            now = self.clock()
            db.execute("DELETE FROM pending WHERE expires <= ?", (now,))
            if previous and db.execute(
                "UPDATE pending SET expires=? WHERE digest=?", (now + 3600, digest(previous))
            ).rowcount:
                return previous
            token = token_urlsafe(24)
            db.execute("INSERT INTO pending VALUES(?, ?)", (digest(token), now + 3600))
            db.execute("""DELETE FROM pending WHERE rowid IN (
                SELECT rowid FROM pending ORDER BY expires DESC, rowid DESC LIMIT -1 OFFSET 10000
            )""")
            return token

    def finish_conversation(self, token, helpful):
        # Consume the token and count the rating in a single transaction.
        with self._connection() as db:
            removed = db.execute("DELETE FROM pending WHERE digest=? AND expires>?",
                                 (digest(token), self.clock()))
            if not removed.rowcount:
                return False
            if helpful is not None:
                db.execute("UPDATE totals SET helpful=helpful+?, unhelpful=unhelpful+?",
                           (int(helpful), int(not helpful)))
            return True

    def record(self, status, cache, duration_ms, work):
        bucket = int(self.clock() // 300)
        with self._connection() as db:
            db.execute("""
                UPDATE totals SET requests=requests+1, duration_ms=duration_ms+?,
                    server_errors=server_errors+?, client_errors=client_errors+?,
                    limited=limited+?, cache_hits=cache_hits+?, lookups=lookups+?,
                    local=local+?, gemini_calls=gemini_calls+?, gemini_requests=gemini_requests+?
            """, (duration_ms, status >= 500, 400 <= status < 500, status == 429,
                  cache == "hit", cache in ("hit", "miss"), work.local, work.calls, work.calls > 0))
            if status == 200 and work.topic and work.outcome:
                db.execute("""INSERT INTO coverage VALUES (?, 1, ?, ?)
                    ON CONFLICT(topic) DO UPDATE SET replies=replies+1,
                    unanswered=unanswered+excluded.unanswered,
                    uncertain=uncertain+excluded.uncertain""",
                    (work.topic, work.outcome == "unanswered", work.outcome == "uncertain"))
            db.execute("""INSERT INTO traffic VALUES (?, 1)
                          ON CONFLICT(bucket) DO UPDATE SET requests=requests+1""", (bucket,))
            db.execute("DELETE FROM traffic WHERE bucket <= ?", (bucket - 12,))

    def snapshot(self):
        with self._connection() as db:
            db.execute("BEGIN")
            now = int(self.clock())
            bucket = now // 300
            data = dict(db.execute("SELECT * FROM totals").fetchone())
            data["coverage"] = [dict(row) for row in db.execute(
                "SELECT * FROM coverage ORDER BY unanswered DESC, uncertain DESC, topic"
            )]
            traffic = dict(db.execute("SELECT bucket, requests FROM traffic"))
        data.pop("id")
        duration = data.pop("duration_ms")
        data["updated"] = now
        data["average_ms"] = round(duration / data["requests"], 1) if data["requests"] else None
        data["traffic"] = [{"start": i * 300, "requests": traffic.get(i, 0)}
                           for i in range(bucket - 11, bucket + 1)]
        return data
