from pathlib import Path

import pytest

from health_monitor.checker import CheckResult
from health_monitor.storage import HealthStorage


def _make_result(url: str, *, is_up: bool = True, status: int | None = 200, error: str | None = None) -> CheckResult:
    return CheckResult(
        url=url,
        checked_at="2026-12-13T12:00:00+00:00",
        is_up=is_up,
        status_code=status,
        latency_ms=42.5 if is_up else None,
        ssl_days_remaining=30 if url.startswith("https://") else None,
        error=error,
    )


def test_save_and_get_latest_by_url(tmp_path: Path) -> None:
    store = HealthStorage(tmp_path / "monitor.db")
    store.save_result(_make_result("https://a.example.com", is_up=False, status=503, error="Down"))
    store.save_result(_make_result("https://a.example.com", is_up=True, status=200))
    store.save_result(_make_result("https://b.example.com", is_up=True, status=200))

    latest = store.get_latest_by_url()
    assert len(latest) == 2
    by_url = {item.url: item for item in latest}
    assert by_url["https://a.example.com"].is_up is True
    assert by_url["https://a.example.com"].status_code == 200
    assert by_url["https://b.example.com"].ssl_days_remaining == 30


def test_save_many_and_get_recent(tmp_path: Path) -> None:
    store = HealthStorage(tmp_path / "monitor.db")
    results = [
        _make_result("https://one.example.com"),
        _make_result("https://two.example.com"),
        _make_result("https://three.example.com"),
    ]
    store.save_many(results)

    recent = store.get_recent(limit=2)
    assert len(recent) == 2
    assert recent[0].url == "https://three.example.com"
    assert recent[1].url == "https://two.example.com"


def test_get_recent_invalid_limit(tmp_path: Path) -> None:
    store = HealthStorage(tmp_path / "monitor.db")
    with pytest.raises(ValueError):
        store.get_recent(limit=0)