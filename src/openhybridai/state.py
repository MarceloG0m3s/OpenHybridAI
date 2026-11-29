"""Persistent event journal. Prompts and generated response bodies are never stored."""

import json
import sqlite3
from contextlib import contextmanager, closing
from pathlib import Path

_SENSITIVE_KEYS = {
    "prompt", "response", "content", "token", "access_token",
    "api_key", "secret", "password", "authorization",
}


def _reject_sensitive_details(value):
    if isinstance(value, dict):
        for key, child in value.items():
            if str(key).lower() in _SENSITIVE_KEYS:
                raise ValueError(f"Sensitive event detail is not allowed: {key}")
            _reject_sensitive_details(child)
    elif isinstance(value, (list, tuple)):
        for child in value:
            _reject_sensitive_details(child)


class StateStore:
    def __init__(self, database_path: Path, *, guard=None, read_only=False):
        self.database_path = Path(database_path)
        self.guard = guard
        self.read_only = read_only
        self._check()
        if read_only:
            return
        self.database_path.parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as connection:
            connection.execute(
                """CREATE TABLE IF NOT EXISTS events (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    event_type TEXT NOT NULL,
                    status TEXT NOT NULL,
                    workload_id TEXT,
                    details_json TEXT NOT NULL DEFAULT '{}'
                )"""
            )

    def _check(self):
        if self.guard is not None:
            self.guard()
        if self.database_path.is_symlink():
            raise ValueError("State database must not be a symbolic link.")

    @contextmanager
    def _connect(self):
        self._check()
        if self.read_only:
            connection = sqlite3.connect(self.database_path.absolute().as_uri() + "?mode=ro", uri=True)
        else:
            connection = sqlite3.connect(self.database_path)
        with closing(connection), connection:
            yield connection

    def record_event(self, event_type, status, workload_id=None, details=None):
        if self.read_only:
            raise ValueError("State database is read-only.")
        safe_details = details or {}
        _reject_sensitive_details(safe_details)
        serialized = json.dumps(safe_details, ensure_ascii=False, sort_keys=True)
        with self._connect() as connection:
            connection.execute(
                """INSERT INTO events (event_type, status, workload_id, details_json)
                   VALUES (?, ?, ?, ?)""",
                (event_type, status, workload_id, serialized),
            )

    def recent_events(self, limit=50):
        if limit < 1 or limit > 500:
            raise ValueError("Event limit must be between 1 and 500.")
        with self._connect() as connection:
            rows = connection.execute(
                """SELECT id, created_at, event_type, status, workload_id, details_json
                   FROM events ORDER BY id DESC LIMIT ?""",
                (limit,),
            ).fetchall()
        return [
            {
                "id": row[0], "created_at": row[1], "event_type": row[2],
                "status": row[3], "workload_id": row[4], "details": json.loads(row[5]),
            }
            for row in rows
        ]

    def validated_backends(self):
        with self._connect() as connection:
            rows = connection.execute(
                """SELECT details_json FROM events
                   WHERE event_type = 'backend_validation' AND status = 'completed'
                   ORDER BY id DESC"""
            ).fetchall()
        backends = set()
        for (details_json,) in rows:
            try:
                backend = json.loads(details_json).get("backend")
            except (AttributeError, json.JSONDecodeError):
                backend = None
            if isinstance(backend, str):
                backends.add(backend)
        return backends
