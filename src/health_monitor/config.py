from __future__ import annotations

import os
from dataclasses import dataclass


@dataclass(frozen=True)
class MonitorConfig:
    targets: tuple[str, ...]
    interval_seconds: int = 60
    timeout_seconds: float = 10.0
    ssl_warn_days: int = 14
    db_path: str = "health_monitor.db"

    @classmethod
    def from_env(cls) -> MonitorConfig:
        raw_targets = os.getenv("MONITOR_TARGETS", "https://example.com")
        targets = tuple(
            url.strip() for url in raw_targets.split(",") if url.strip()
        )
        if not targets:
            raise ValueError("MONITOR_TARGETS must contain at least one URL")

        interval = int(os.getenv("MONITOR_INTERVAL_SECONDS", "60"))
        timeout = float(os.getenv("MONITOR_TIMEOUT_SECONDS", "10.0"))
        ssl_warn_days = int(os.getenv("SSL_WARN_DAYS", "14"))
        db_path = os.getenv("DB_PATH", "health_monitor.db").strip() or "health_monitor.db"

        if interval < 1:
            raise ValueError("MONITOR_INTERVAL_SECONDS must be greater than or equal to 1")
        if timeout <= 0:
            raise ValueError("MONITOR_TIMEOUT_SECONDS must be greater than 0")
        if ssl_warn_days < 0:
            raise ValueError("SSL_WARN_DAYS must be greater than or equal to 0")

        return cls(
            targets=targets,
            interval_seconds=interval,
            timeout_seconds=timeout,
            ssl_warn_days=ssl_warn_days,
            db_path=db_path,
        )