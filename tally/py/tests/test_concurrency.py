"""Overdraft protection must hold when transfers race each other."""

import httpx

from tests.conftest import auth
from tests.support.concurrency import run_together


def test_concurrent_transfers_cannot_overdraw(base_url, client, make_account, fund):
    a, b = make_account("alice-token"), make_account("bob-token")
    fund(a, 1000)

    def spend():
        with httpx.Client(base_url=base_url, timeout=30) as c:
            return c.post("/transfers", headers=auth("alice-token"), json={"from_account": a, "to_account": b, "amount": 100}).status_code

    statuses = run_together([spend] * 20)

    assert statuses.count(201) == 10
    assert statuses.count(422) == 10
    assert client.get(f"/accounts/{a}/balance", headers=auth("alice-token")).json()["balance"] == 0
