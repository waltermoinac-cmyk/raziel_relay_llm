"""Anonymous log of questions and answers, for reviewing answer quality.

Each row holds only what is needed to review an answer: the hour it was asked
(UTC, truncated to the hour), tier, question, answer, models, response time
and status. Nothing that identifies the visitor is stored: no IP address, no
part of one, no user agent, no cookie or browser fingerprint. Rows older than
the retention period are deleted automatically.
"""
import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path
from threading import Lock

SCHEMA = """
CREATE TABLE IF NOT EXISTS answers (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    asked_hour TEXT NOT NULL,
    tier TEXT NOT NULL,
    question TEXT NOT NULL,
    answer TEXT NOT NULL,
    models TEXT NOT NULL,
    latency_ms INTEGER NOT NULL,
    status TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS answers_asked_hour ON answers (asked_hour);
"""

COLUMNS = ("id", "asked_hour", "tier", "question", "answer", "models", "latency_ms", "status")


def _hour(moment):
    return moment.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:00Z")


class AnswerLog:
    """Append-only SQLite log with automatic deletion after ``retention_days``."""

    def __init__(self, path, retention_days=30, clock=lambda: datetime.now(timezone.utc)):
        if retention_days < 1:
            raise ValueError("retention_days must be positive")
        self._path = Path(path)
        self._path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        self._retention = timedelta(days=retention_days)
        self._clock = clock
        self._lock = Lock()
        with self._connect() as db:
            db.executescript(SCHEMA)

    def _connect(self):
        return sqlite3.connect(self._path, timeout=10)

    def record(self, tier, question, answer, models, latency_ms, status):
        """Store one answer and delete rows past the retention period."""
        now = self._clock()
        cutoff = _hour(now - self._retention)
        with self._lock, self._connect() as db:
            db.execute(
                "INSERT INTO answers (asked_hour, tier, question, answer, models, latency_ms, status)"
                " VALUES (?, ?, ?, ?, ?, ?, ?)",
                (_hour(now), tier, question, answer, models, int(latency_ms), status),
            )
            db.execute("DELETE FROM answers WHERE asked_hour < ?", (cutoff,))

    def rows(self, limit=None):
        """Return stored rows, newest first, as dictionaries."""
        query = f"SELECT {', '.join(COLUMNS)} FROM answers ORDER BY id DESC"
        params = ()
        if limit is not None:
            query += " LIMIT ?"
            params = (int(limit),)
        with self._lock, self._connect() as db:
            return [dict(zip(COLUMNS, row)) for row in db.execute(query, params)]
