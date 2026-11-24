"""Integration tests through the HTTP API, against real Postgres and Redis."""

from datetime import date, datetime, timezone

from tests.conftest import auth


def test_create_account(client):
    r = client.post("/accounts", headers=auth("alice-token"), json={"currency": "EUR", "display_name": "  Holiday fund "})
    assert r.status_code == 201
    body = r.json()
    assert body["owner"] == "alice"
    assert body["display_name"] == "Holiday fund"
    assert body["id"].startswith("acc_")


def test_create_account_needs_a_token(client):
    r = client.post("/accounts", json={"currency": "EUR", "display_name": "x"})
    assert r.status_code == 401


def test_unknown_currency_rejected(client):
    r = client.post("/accounts", headers=auth("alice-token"), json={"currency": "XYZ", "display_name": "x"})
    assert r.status_code == 400
    assert r.json()["error"]["code"] == "invalid_currency"


def test_users_cannot_give_themselves_an_overdraft(client):
    r = client.post("/accounts", headers=auth("alice-token"), json={"currency": "USD", "display_name": "x", "overdraft_limit": 500})
    assert r.status_code == 403


def test_transfer_moves_money(client, make_account, fund):
    a, b = make_account("alice-token"), make_account("bob-token")
    fund(a, 1000)
    r = client.post("/transfers", headers=auth("alice-token"), json={"from_account": a, "to_account": b, "amount": 300})
    assert r.status_code == 201
    assert client.get(f"/accounts/{a}/balance", headers=auth("alice-token")).json()["balance"] == 700
    assert client.get(f"/accounts/{b}/balance", headers=auth("bob-token")).json()["balance"] == 300


def test_transfer_rejects_insufficient_funds(client, make_account, fund):
    a, b = make_account("alice-token"), make_account("bob-token")
    fund(a, 100)
    r = client.post("/transfers", headers=auth("alice-token"), json={"from_account": a, "to_account": b, "amount": 101})
    assert r.status_code == 422
    assert r.json()["error"]["code"] == "insufficient_funds"


def test_transfer_currency_mismatch(client, make_account, fund):
    a, b = make_account("alice-token", "USD"), make_account("bob-token", "EUR")
    fund(a, 100)
    r = client.post("/transfers", headers=auth("alice-token"), json={"from_account": a, "to_account": b, "amount": 10})
    assert r.status_code == 400


def test_transfer_is_idempotent(client, make_account, fund):
    a, b = make_account("alice-token"), make_account("bob-token")
    fund(a, 1000)
    request = {"from_account": a, "to_account": b, "amount": 250}
    first = client.post("/transfers", headers={**auth("alice-token"), "Idempotency-Key": "k-1"}, json=request)
    second = client.post("/transfers", headers={**auth("alice-token"), "Idempotency-Key": "k-1"}, json=request)
    assert first.status_code == second.status_code == 201
    assert first.json()["id"] == second.json()["id"]
    assert client.get(f"/accounts/{a}/balance", headers=auth("alice-token")).json()["balance"] == 750


def test_cannot_read_someone_elses_balance(client, make_account):
    a = make_account("alice-token")
    r = client.get(f"/accounts/{a}/balance", headers=auth("bob-token"))
    assert r.status_code == 403


def test_refund(client, make_account, fund):
    a, b = make_account("alice-token"), make_account("bob-token")
    fund(a, 1000)
    t = client.post("/transfers", headers=auth("alice-token"), json={"from_account": a, "to_account": b, "amount": 400}).json()
    r = client.post("/refunds", headers=auth("bob-token"), json={"transfer_id": t["id"], "amount": 150})
    assert r.status_code == 201
    assert r.json()["remaining"] == 250


def test_refund_cannot_exceed_transfer(client, make_account, fund):
    a, b = make_account("alice-token"), make_account("bob-token")
    fund(a, 1000)
    t = client.post("/transfers", headers=auth("alice-token"), json={"from_account": a, "to_account": b, "amount": 400}).json()
    r = client.post("/refunds", headers=auth("bob-token"), json={"transfer_id": t["id"], "amount": 401})
    assert r.status_code == 422


def test_statement_totals(client, make_account, fund):
    a, b = make_account("alice-token"), make_account("bob-token")
    fund(a, 1000)
    client.post("/transfers", headers=auth("alice-token"), json={"from_account": a, "to_account": b, "amount": 300})
    s = client.get(f"/accounts/{a}/statement", headers=auth("alice-token")).json()
    assert s["total_in"] == 1000
    assert s["total_out"] == 300
    assert s["closing_balance"] == 700
    assert [e["balance_after"] for e in s["entries"]] == [1000, 700]


def test_statement_today(client, make_account, fund):
    a = make_account("alice-token")
    fund(a, 500)
    today = datetime.now(timezone.utc).date().isoformat()  # tally's days are UTC days
    s = client.get(f"/accounts/{a}/statement", params={"from": today}, headers=auth("alice-token")).json()
    assert len(s["entries"]) == 1


def test_statement_rejects_backwards_range(client, make_account):
    a = make_account("alice-token")
    r = client.get(f"/accounts/{a}/statement", params={"from": "2026-03-02", "to": "2026-03-01"}, headers=auth("alice-token"))
    assert r.status_code == 400
