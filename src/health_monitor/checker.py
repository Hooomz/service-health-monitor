from __future__ import annotations

import asyncio
import ssl
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from urllib.parse import urlparse

import httpx


@dataclass(frozen=True)
class CheckResult:
    url: str
    checked_at: str
    is_up: bool
    status_code: int | None
    latency_ms: float | None
    ssl_days_remaining: int | None
    error: str | None


def _parse_ssl_expiry_days(not_after: str | None) -> int | None:
    if not not_after:
        return None
    # OpenSSL standard format, e.g. "May 25 12:00:00 2027 GMT"
    expiry_dt = datetime.strptime(not_after, "%b %d %H:%M:%S %Y %Z").replace(tzinfo=timezone.utc)
    now_dt = datetime.now(timezone.utc)
    delta = expiry_dt - now_dt
    return max(0, delta.days)


def fetch_ssl_days_remaining(hostname: str, port: int = 443, timeout: float = 10.0) -> int | None:
    context = ssl.create_default_context()
    with ssl.create_connection((hostname, port), timeout=timeout) as sock:
        with context.wrap_socket(sock, server_hostname=hostname) as tls_sock:
            cert = tls_sock.getpeercert()
            if not cert:
                return None
            return _parse_ssl_expiry_days(cert.get("notAfter"))


async def check_target(
    client: httpx.AsyncClient,
    url: str,
    timeout: float = 10.0,
) -> CheckResult:
    checked_at = datetime.now(timezone.utc).isoformat()
    parsed = urlparse(url)
    hostname = parsed.hostname
    port = parsed.port or (443 if parsed.scheme == "https" else 80)

    ssl_days: int | None = None
    if parsed.scheme == "https" and hostname:
        try:
            ssl_days = await asyncio.to_thread(
                fetch_ssl_days_remaining,
                hostname,
                443 if parsed.port is None else port,
                timeout,
            )
        except Exception:
            ssl_days = None

    start = time.perf_counter()
    try:
        response = await client.get(url, timeout=timeout, follow_redirects=True)
        elapsed_ms = round((time.perf_counter() - start) * 1000, 2)
        is_up = 200 <= response.status_code < 400
        return CheckResult(
            url=url,
            checked_at=checked_at,
            is_up=is_up,
            status_code=response.status_code,
            latency_ms=elapsed_ms,
            ssl_days_remaining=ssl_days,
            error=None if is_up else f"Unexpected HTTP status {response.status_code}",
        )
    except httpx.HTTPError as exc:
        elapsed_ms = round((time.perf_counter() - start) * 1000, 2)
        return CheckResult(
            url=url,
            checked_at=checked_at,
            is_up=False,
            status_code=None,
            latency_ms=elapsed_ms,
            ssl_days_remaining=ssl_days,
            error=str(exc) or exc.__class__.__name__,
        )


async def run_checks(
    targets: tuple[str, ...] | list[str],
    timeout: float = 10.0,
) -> list[CheckResult]:
    async with httpx.AsyncClient() as client:
        tasks = [check_target(client, url, timeout=timeout) for url in targets]
        return list(await asyncio.gather(*tasks))