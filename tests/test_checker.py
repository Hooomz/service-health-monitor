from datetime import datetime, timedelta, timezone
from unittest.mock import AsyncMock, MagicMock, patch

import httpx
import pytest

from health_monitor.checker import _parse_ssl_expiry_days, check_target, run_checks


def test_parse_ssl_expiry_days_future() -> None:
    future_dt = datetime.now(timezone.utc) + timedelta(days=30)
    formatted = future_dt.strftime("%b %d %H:%M:%S %Y %Z")
    days = _parse_ssl_expiry_days(formatted)
    assert days is not None
    assert 29 <= days <= 30


@pytest.mark.asyncio
async def test_check_target_success() -> None:
    mock_response = MagicMock()
    mock_response.status_code = 200

    mock_client = MagicMock(spec=httpx.AsyncClient)
    mock_client.get = AsyncMock(return_value=mock_response)

    with patch("health_monitor.checker.fetch_ssl_days_remaining", return_value=45):
        result = await check_target(mock_client, "https://example.com", timeout=5.0)

    assert result.is_up is True
    assert result.status_code == 200
    assert result.ssl_days_remaining == 45
    assert result.latency_ms is not None
    assert result.error is None


@pytest.mark.asyncio
async def test_check_target_http_error_status() -> None:
    mock_response = MagicMock()
    mock_response.status_code = 503

    mock_client = MagicMock(spec=httpx.AsyncClient)
    mock_client.get = AsyncMock(return_value=mock_response)

    with patch("health_monitor.checker.fetch_ssl_days_remaining", return_value=20):
        result = await check_target(mock_client, "https://api.example.com/health", timeout=5.0)

    assert result.is_up is False
    assert result.status_code == 503
    assert result.error == "Unexpected HTTP status 503"


@pytest.mark.asyncio
async def test_check_target_network_exception() -> None:
    mock_client = MagicMock(spec=httpx.AsyncClient)
    mock_client.get = AsyncMock(side_effect=httpx.ConnectTimeout("timed out"))

    with patch("health_monitor.checker.fetch_ssl_days_remaining", return_value=None):
        result = await check_target(mock_client, "https://slow.example.com", timeout=1.0)

    assert result.is_up is False
    assert result.status_code is None
    assert "timed out" in (result.error or "")


@pytest.mark.asyncio
async def test_run_checks_multiple_targets() -> None:
    mock_response = MagicMock()
    mock_response.status_code = 200

    with (
        patch("health_monitor.checker.httpx.AsyncClient") as mock_client_cls,
        patch("health_monitor.checker.fetch_ssl_days_remaining", return_value=60),
    ):
        instance = MagicMock()
        instance.get = AsyncMock(return_value=mock_response)
        instance.__aenter__ = AsyncMock(return_value=instance)
        instance.__aexit__ = AsyncMock(return_value=None)
        mock_client_cls.return_value = instance

        results = await run_checks(["https://a.example.com", "https://b.example.com"])

    assert len(results) == 2
    assert all(r.is_up for r in results)