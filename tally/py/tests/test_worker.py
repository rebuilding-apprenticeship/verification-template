"""The background worker: statements and webhook delivery."""

import threading
import time
from datetime import datetime, timedelta, timezone

from tally import clock, db as tally_db, worker
from tests.conftest import auth


def test_nightly_statements_generated_once(settings, make_account, fund, db):
    a = make_account("alice-token")
    fund(a, 100)
    tomorrow = clock.now() + timedelta(days=1)
    pool = tally_db.make_pool(settings.database_url, max_size=2)
    try:
        worker.run_once(pool, settings, tomorrow)
        worker.run_once(pool, settings, tomorrow)
    finally:
        pool.close()
    rows = db.execute("SELECT body FROM statements WHERE account_id = %s", (a,)).fetchall()
    assert len(rows) == 1
    assert rows[0]["body"]["closing_balance"] == 100


def test_failed_webhook_is_retried_later(settings, client, make_account, fund, webhook_receiver, db):
    a = make_account("hooked-token")
    fund(a, 100)
    webhook_receiver.status = 500
    pool = tally_db.make_pool(settings.database_url, max_size=2)
    try:
        now = clock.now()
        worker.run_once(pool, settings, now)
        row = db.execute("SELECT status, attempts, next_attempt_at FROM webhook_deliveries WHERE payload->'data'->>'to_account' = %s", (a,)).fetchone()
        assert row["status"] == "pending"
        assert row["attempts"] == 1
        assert row["next_attempt_at"] > now

        webhook_receiver.status = 200
        worker.run_once(pool, settings, now + timedelta(minutes=5))
    finally:
        webhook_receiver.status = 200
        pool.close()
    row = db.execute("SELECT status FROM webhook_deliveries WHERE payload->'data'->>'to_account' = %s", (a,)).fetchone()
    assert row["status"] == "delivered"


def test_background_worker_delivers_webhooks(settings, make_account, fund, webhook_receiver):
    pool = tally_db.make_pool(settings.database_url, max_size=2)
    stop = threading.Event()

    def loop():
        while not stop.is_set():
            worker.run_once(pool, settings)
            stop.wait(0.25)

    thread = threading.Thread(target=loop, daemon=True)
    thread.start()
    try:
        a = make_account("hooked-token")
        before = len(webhook_receiver.received)
        fund(a, 100)
        time.sleep(0.3)
        assert len(webhook_receiver.received) == before + 1
    finally:
        stop.set()
        thread.join(5)
        pool.close()
