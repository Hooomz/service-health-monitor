from __future__ import annotations

import argparse
import asyncio
import json
import sys
from dataclasses import asdict

from health_monitor.checker import CheckResult, run_checks
from health_monitor.config import MonitorConfig
from health_monitor.storage import HealthStorage, StoredCheck


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="health-monitor",
        description="Async HTTP health and TLS/SSL certificate expiration monitor",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    check_once_cmd = subparsers.add_parser(
        "check-once",
        help="Run a single health and SSL check across all configured targets",
    )
    check_once_cmd.add_argument("--json", action="store_true", help="Output results as JSON")

    watch_cmd = subparsers.add_parser(
        "watch",
        help="Run continuous checks on a fixed interval until interrupted",
    )
    watch_cmd.add_argument(
        "--iterations",
        type=int,
        default=None,
        help="Optional number of loop iterations (useful for testing or bounded runs)",
    )

    status_cmd = subparsers.add_parser(
        "status",
        help="Show latest recorded status per target from storage",
    )
    status_cmd.add_argument("--json", action="store_true", help="Output latest status as JSON")

    return parser


def _ssl_warning(days_remaining: int | None, warn_days: int) -> str | None:
    if days_remaining is not None and days_remaining <= warn_days:
        return f"SSL expires in {days_remaining}d (<= {warn_days}d)"
    return None


def _print_check_summary(results: list[CheckResult], warn_days: int) -> None:
    for item in results:
        state = "UP" if item.is_up else "DOWN"
        latency = f"{item.latency_ms}ms" if item.latency_ms is not None else "N/A"
        ssl_info = f"{item.ssl_days_remaining}d" if item.ssl_days_remaining is not None else "N/A"
        warn = _ssl_warning(item.ssl_days_remaining, warn_days)
        warn_suffix = f" | WARNING: {warn}" if warn else ""
        err_suffix = f" | ERROR: {item.error}" if item.error else ""
        print(
            f"[{state}] {item.url} | status={item.status_code} | "
            f"latency={latency} | ssl={ssl_info}{warn_suffix}{err_suffix}"
        )


def _print_stored_status(records: list[StoredCheck], warn_days: int) -> None:
    if not records:
        print("No recorded checks yet.")
        return
    for row in records:
        state = "UP" if row.is_up else "DOWN"
        latency = f"{row.latency_ms}ms" if row.latency_ms is not None else "N/A"
        ssl_info = f"{row.ssl_days_remaining}d" if row.ssl_days_remaining is not None else "N/A"
        warn = _ssl_warning(row.ssl_days_remaining, warn_days)
        warn_suffix = f" | WARNING: {warn}" if warn else ""
        print(
            f"[{state}] {row.url} | status={row.status_code} | latency={latency} | "
            f"ssl={ssl_info} | last_checked={row.checked_at}{warn_suffix}"
        )


async def _run_watch(config: MonitorConfig, storage: HealthStorage, iterations: int | None) -> int:
    count = 0
    try:
        while iterations is None or count < iterations:
            results = await run_checks(config.targets, timeout=config.timeout_seconds)
            storage.save_many(results)
            _print_check_summary(results, config.ssl_warn_days)
            count += 1
            if iterations is None or count < iterations:
                await asyncio.sleep(config.interval_seconds)
    except asyncio.CancelledError:
        return 0
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    try:
        config = MonitorConfig.from_env()
        storage = HealthStorage(config.db_path)

        if args.command == "check-once":
            results = asyncio.run(run_checks(config.targets, timeout=config.timeout_seconds))
            storage.save_many(results)
            if args.json:
                print(json.dumps([asdict(r) for r in results], indent=2))
            else:
                _print_check_summary(results, config.ssl_warn_days)
            return 0 if all(r.is_up for r in results) else 1

        if args.command == "watch":
            if args.iterations is not None and args.iterations < 1:
                raise ValueError("--iterations must be greater than or equal to 1")
            return asyncio.run(_run_watch(config, storage, args.iterations))

        if args.command == "status":
            records = storage.get_latest_by_url()
            if args.json:
                print(json.dumps([asdict(row) for row in records], indent=2))
            else:
                _print_stored_status(records, config.ssl_warn_days)
            return 0

    except (ValueError, KeyboardInterrupt):
        print("Monitor stopped or invalid configuration.", file=sys.stderr)
        return 1

    return 1


if __name__ == "__main__":
    raise SystemExit(main())