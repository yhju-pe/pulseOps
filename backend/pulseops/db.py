"""SQLite storage for targets and incident history.

Only the IOC process opens the database, from its event loop thread. Each method
is one short transaction.
"""

import sqlite3
from dataclasses import asdict, fields

from .config import Target

CLOSE_REASONS = ("recovered", "paused", "reconfigured", "deleted")
TARGET_COLUMNS = tuple(field.name for field in fields(Target))

SCHEMA = """
CREATE TABLE IF NOT EXISTS targets (
    id TEXT PRIMARY KEY, name TEXT NOT NULL, kind TEXT NOT NULL,
    url TEXT NOT NULL, host TEXT NOT NULL, port INTEGER NOT NULL,
    interval_s REAL NOT NULL, timeout_s REAL NOT NULL, degraded_ms REAL NOT NULL,
    failure_threshold INTEGER NOT NULL, enabled INTEGER NOT NULL DEFAULT 1
);
-- No foreign key: history must outlive a deleted target.
CREATE TABLE IF NOT EXISTS incidents (
    id INTEGER PRIMARY KEY, target_id TEXT NOT NULL, target_name TEXT NOT NULL,
    opened_at REAL NOT NULL, open_message TEXT NOT NULL,
    acked_at REAL,                      -- operator saw it; not a recovery
    closed_at REAL, close_reason TEXT, close_message TEXT
);
-- At most one open incident per target.
CREATE UNIQUE INDEX IF NOT EXISTS one_open_incident
    ON incidents (target_id) WHERE closed_at IS NULL;
"""


class Database:
    def __init__(self, path: str) -> None:
        self._connection = sqlite3.connect(path)
        self._connection.row_factory = sqlite3.Row
        with self._connection:
            self._connection.executescript(SCHEMA)

    def close(self) -> None:
        self._connection.close()

    def _write(self, sql: str, values: tuple = ()) -> int:
        with self._connection:  # commits, or rolls back on an exception
            return self._connection.execute(sql, values).rowcount

    # targets

    def list_targets(self) -> list[tuple[Target, bool]]:
        rows = self._connection.execute("SELECT * FROM targets ORDER BY rowid")
        return [(Target(**{name: row[name] for name in TARGET_COLUMNS}),
                 bool(row["enabled"])) for row in rows]

    def add_target(self, target: Target, enabled: bool = True) -> None:
        columns = (*TARGET_COLUMNS, "enabled")
        marks = ", ".join("?" for _ in columns)
        self._write(f"INSERT INTO targets ({', '.join(columns)}) VALUES ({marks})",
                    (*asdict(target).values(), int(enabled)))

    def update_target(self, target: Target) -> None:
        names = TARGET_COLUMNS[1:]
        assignments = ", ".join(f"{name} = ?" for name in names)
        values = asdict(target)
        self._write(f"UPDATE targets SET {assignments} WHERE id = ?",
                    (*(values[name] for name in names), target.id))

    def set_enabled(self, target_id: str, enabled: bool) -> None:
        self._write("UPDATE targets SET enabled = ? WHERE id = ?",
                    (int(enabled), target_id))

    def remove_target(self, target_id: str) -> None:
        self._write("DELETE FROM targets WHERE id = ?", (target_id,))

    # incidents

    def incident_state(self, target_id: str) -> str:
        row = self._connection.execute(
            "SELECT acked_at FROM incidents WHERE target_id = ? AND closed_at IS NULL",
            (target_id,)).fetchone()
        if row is None:
            return "NONE"
        return "OPEN" if row["acked_at"] is None else "ACKED"

    def open_incident_id(self, target_id: str) -> int:
        """0 when no incident is open."""
        row = self._connection.execute(
            "SELECT id FROM incidents WHERE target_id = ? AND closed_at IS NULL",
            (target_id,)).fetchone()
        return 0 if row is None else row["id"]

    def open_incident(self, target_id: str, name: str, message: str,
                      at: float) -> bool:
        """False when an incident is already open."""
        return self._write(
            "INSERT OR IGNORE INTO incidents "
            "(target_id, target_name, opened_at, open_message) VALUES (?, ?, ?, ?)",
            (target_id, name, at, message)) == 1

    def acknowledge(self, target_id: str, at: float, incident_id: int) -> bool:
        """Only the named incident: a late command must not reach a newer one."""
        return self._write(
            "UPDATE incidents SET acked_at = ? WHERE id = ? AND target_id = ? "
            "AND closed_at IS NULL AND acked_at IS NULL",
            (at, incident_id, target_id)) == 1

    def close_incident(self, target_id: str, reason: str, at: float,
                       message: str) -> bool:
        if reason not in CLOSE_REASONS:
            raise ValueError(f"unknown close reason: {reason}")
        return self._write(
            "UPDATE incidents SET closed_at = ?, close_reason = ?, close_message = ? "
            "WHERE target_id = ? AND closed_at IS NULL",
            (at, reason, message, target_id)) == 1

    def list_incidents(self, limit: int = 200) -> list[dict]:
        rows = self._connection.execute(
            "SELECT * FROM incidents ORDER BY opened_at DESC, id DESC LIMIT ?",
            (limit,))
        return [{"id": row["id"], "targetId": row["target_id"],
                 "targetName": row["target_name"], "openedAt": row["opened_at"],
                 "openMessage": row["open_message"], "ackedAt": row["acked_at"],
                 "closedAt": row["closed_at"], "closeReason": row["close_reason"],
                 "closeMessage": row["close_message"]} for row in rows]
