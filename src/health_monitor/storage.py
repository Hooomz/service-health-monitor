from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from pathlib import Path

from health_monitor.checker import CheckResult


@dataclass(frozen=True)
class StoredCheck:
    id: int
    url: str
    checked_at: str
    is_up: bool
    status_code: int | None
    latency_ms: float | None
    ssl_days_remaining: int | None
    error: str | None


class HealthStorage:
    def __init__(self, db_path: str | Path) -> None:
        self.db_path = Path(db_path)
        if self.db_path != Path(":memory:"):
            self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path))
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS check_results (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    url TEXT NOT NULL,
                    checked_at TEXT NOT NULL,
                    is_up INTEGER NOT NULL,
                    status_code INTEGER,
                    latency_ms REAL,
                    ssl_days_remaining INTEGER,
                    error TEXT
                )
                """
            )
            conn.execute(
                """
                CREATE INDEX IF NOT EXISTS idx_check_results_url_id
                ON check_results (url, id DESC)
                """
            )

    def save_result(self, result: CheckResult) -> int:
        with self._connect() as conn:
            cursor = conn.execute(
                """
                INSERT INTO check_results (
                    url, checked_at, is_up, status_code, latency_ms, ssl_days_remaining, error
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    result.url,
                    result.checked_at,
                    1 if result.is_up else 0,
                    result.status_code,
                    result.latency_ms,
                    result.ssl_days_remaining,
                    result.error,
                ),
            )
            return int(cursor.lastrowid)

    def save_many(self, results: list[CheckResult]) -> None:
        if not results:
            return
        rows = [
            (
                r.url,
                r.checked_at,
                1 if r.is_up else 0,
                r.status_code,
                r.latency_ms,
                r.ssl_days_remaining,
                r.error,
            )
            for r in results
        ]
        with self._connect() as conn:
            conn.executemany(
                """
                INSERT INTO check_results (
                    url, checked_at, is_up, status_code, latency_ms, ssl_days_remaining, error
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                rows,
            )

    def get_latest_by_url(self) -> list[StoredCheck]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT id, url, checked_at, is_up, status_code, latency_ms, ssl_days_remaining, error
                FROM check_results
                WHERE id IN (
                    SELECT MAX(id) FROM check_results GROUP BY url
                )
                ORDER BY url ASC
                """
            ).fetchall()
        return [self._row_to_stored(row) for row in rows]

    def get_recent(self, limit: int = 20) -> list[StoredCheck]:
        if limit < 1:
            raise ValueError("limit must be greater than or equal to 1")
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT id, url, checked_at, is_up, status_code, latency_ms, ssl_days_remaining, error
                FROM check_results
                ORDER BY id DESC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()
        return [self._row_to_stored(row) for row in rows]

    @staticmethod
    def _row_to_stored(row: sqlite3.Row) -> StoredCheck:
        return StoredCheck(
            id=int(row["id"]),
            url=str(row["url"]),
            checked_at=str(row["checked_at"]),
            is_up=bool(row["is_up"]),
            status_code=row["status_code"],
            latency_ms=row["latency_ms"],
            ssl_days_remaining=row["ssl_days_remaining"],
            error=row["error"],
        )