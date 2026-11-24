"""Helpers for the VER-08 hunts, copied into tests/learner/ by `python run.py start`. Yours to use and change.

    together(n, call)          start n calls at the same instant (threads behind a barrier)
    sessions(database_url, 2)  two Postgres sessions you step by hand, to force an interleaving
    run_worker(settings, now)  one worker pass at a chosen instant (a controllable clock)
    backdate(db, account, t)   move an account and its entries to instant t
"""

from __future__ import annotations

import contextlib
import threading
from datetime import datetime
from typing import Any, Callable

import psycopg
from psycopg.rows import dict_row

from tally import db as tally_db, worker


def together(n: int, call: Callable[[int], Any], timeout: float = 60) -> list[Any]:
    """Run call(0) … call(n-1) in n threads released together. Returns results (or exceptions) in order."""
    barrier = threading.Barrier(n)
    out: list[Any] = [None] * n

    def run(i: int) -> None:
        barrier.wait()
        try:
            out[i] = call(i)
        except Exception as e:  # noqa: BLE001
            out[i] = e

    threads = [threading.Thread(target=run, args=(i,)) for i in range(n)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(timeout)
    return out


@contextlib.contextmanager
def sessions(database_url: str, n: int = 2):
    """n separate connections, not in autocommit: each conn.execute is one step of its transaction.
    Run statements on them in the order you want to test, then conn.commit()."""
    conns = [psycopg.connect(database_url, row_factory=dict_row) for _ in range(n)]
    try:
        yield conns
    finally:
        for c in conns:
            c.close()


def run_worker(settings, now: datetime) -> dict:
    pool = tally_db.make_pool(settings.database_url, max_size=2)
    try:
        return worker.run_once(pool, settings, now)
    finally:
        pool.close()


def backdate(db, account_id: str, when: datetime) -> None:
    db.execute("UPDATE accounts SET created_at = %s WHERE id = %s", (when, account_id))
    db.execute("UPDATE ledger_entries SET created_at = %s WHERE account_id = %s", (when, account_id))
