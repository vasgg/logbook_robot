# Logbook

Telegram bot for tracking content consumption.

## Sentry

Sentry runs only in production when `SENTRY_DSN` is set. SDK 3 reports error logs
as issues and INFO+ logs as breadcrumbs; the separate Sentry Logs stream remains
disabled. Data collection explicitly retains the SDK 2 privacy policy, including
scrubbing sensitive local variables. Tracing stays at 10%; profiling is disabled.

SDK 3 streams individual spans instead of transactions. Searches based on old
span operation names may need updating; see the
[SDK migration guide](https://docs.sentry.io/platforms/python/migration/2.x-to-3.x/).

## Checks

- Install dependencies: `uv sync --all-groups`.
- Offline Sentry checks: `uv run python -m unittest discover -s tests -v`.
- Lint: `uv run ruff check src/bot/main.py src/bot/internal/sentry_config.py tests`.
