# Service Health & SSL Monitor

An asynchronous Python CLI and Docker service for monitoring HTTP endpoints, response latency, and TLS/SSL certificate expiration dates with SQLite persistence.

## Features

- **Async HTTP Checks:** Concurrently probes target URLs using `asyncio` and `httpx` to record HTTP status codes, response latency (`ms`), and errors.
- **TLS/SSL Expiry Monitoring:** Inspects `X.509` certificates over TLS and flags certificates nearing expiration (`SSL_WARN_DAYS`).
- **SQLite History:** Stores check history and serves latest target status via `health-monitor status`.
- **CLI & JSON Output:** Supports `check-once`, `watch`, and `status` commands, plus `--json` output.
- **Docker Ready:** Ships with a `Dockerfile` and `docker-compose.yml` with persistent volume storage.

## Local Setup

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
cp .env.example .env
```

## CLI Usage

```bash
health-monitor check-once
health-monitor check-once --json
health-monitor status
health-monitor watch
```

## Docker Usage

```bash
cp .env.example .env
docker compose up -d --build
docker compose logs -f
```

## Development & Testing

```bash
ruff check .
pytest -v
```