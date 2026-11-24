"""The background worker: nightly statements and webhook delivery.

`python -m tally worker` loops forever; `python -m tally worker --once [--now <instant>]` does one
pass and prints what it did, which is how tests drive it.
"""

from __future__ import annotations

import json
import logging
import time
from datetime import datetime, timedelta, timezone

from psycopg.types.json import Jsonb

from . import clock, webhooks
from .statements import build_statement

log = logging.getLogger("tally.worker")


def statement_period(now: datetime) -> tuple[datetime, datetime]:
    """The previous whole UTC day."""
    end = now.astimezone(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
    return end - timedelta(days=1), end


def generate_statements(pool, now: datetime) -> int:
    start, end = statement_period(now)
    made = 0
    with pool.connection() as conn:
        accounts = conn.execute(
            "SELECT a.* FROM accounts a WHERE a.created_at < %s AND NOT EXISTS "
            "(SELECT 1 FROM statements s WHERE s.account_id = a.id AND s.period_start = %s) ORDER BY a.id",
            (end, start),
        ).fetchall()
    for account in accounts:
        with pool.connection() as conn:
            body = build_statement(conn, account, start, end)
            row = conn.execute(
                "INSERT INTO statements (account_id, period_start, period_end, body, generated_at) "
                "VALUES (%s, %s, %s, %s, %s) ON CONFLICT DO NOTHING RETURNING account_id",
                (account["id"], start, end, Jsonb(body), clock.now()),
            ).fetchone()
            made += row is not None
    return made


def run_once(pool, settings, now: datetime | None = None) -> dict[str, int]:
    now = now or clock.now()
    summary = {"statements": generate_statements(pool, now)}
    summary.update(webhooks.deliver_due(pool, now, settings.webhook_timeout_seconds))
    return summary


def run_forever(pool, settings, interval: float = 5.0) -> None:
    while True:
        try:
            summary = run_once(pool, settings)
            if any(summary.values()):
                log.info("worker pass: %s", json.dumps(summary))
        except Exception:
            log.exception("worker pass failed")
        time.sleep(interval)
