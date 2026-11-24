"""Fixtures for tally's tests.

Integration tests run against real Postgres and Redis (your codespace runs both; see the track README). Each test
session gets its own database and Redis key prefix, and one real tally server on a free port.
"""

from __future__ import annotations

import json
import os
import secrets
import socket
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import httpx
import psycopg
import pytest
import redis
import uvicorn
from psycopg import sql
from psycopg.rows import dict_row

from tally import config
from tally.app import create_app

PG_ADMIN = os.environ.get("TALLY_TEST_POSTGRES", "postgresql://postgres:postgres@localhost:5432/postgres")
REDIS = os.environ.get("TALLY_TEST_REDIS", "redis://localhost:6379/0")

TOKENS = {
    "alice-token": {"owner": "alice", "role": "user"},
    "bob-token": {"owner": "bob", "role": "user"},
    "hooked-token": {"owner": "hooked", "role": "user"},
    "admin-token": {"owner": "ops", "role": "admin"},
}


def _url_for(database: str) -> str:
    return psycopg.conninfo.make_conninfo(PG_ADMIN, dbname=database)


@pytest.fixture(scope="session")
def database_url():
    name = f"tally_test_{secrets.token_hex(4)}"
    try:
        with psycopg.connect(PG_ADMIN, autocommit=True, connect_timeout=5) as conn:
            conn.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(name)))
    except psycopg.OperationalError as e:
        pytest.exit(f"Can't reach Postgres at {PG_ADMIN}. Start them first: see the track README, or run `python run.py doctor`.\n{e}", returncode=3)
    yield _url_for(name)
    with psycopg.connect(PG_ADMIN, autocommit=True) as conn:
        conn.execute(sql.SQL("DROP DATABASE IF EXISTS {} WITH (FORCE)").format(sql.Identifier(name)))


@pytest.fixture(scope="session")
def redis_prefix():
    prefix = f"test-{secrets.token_hex(4)}:"
    yield prefix
    r = redis.Redis.from_url(REDIS)
    for key in r.scan_iter(f"{prefix}*"):
        r.delete(key)
    r.close()


class Receiver(BaseHTTPRequestHandler):
    """A webhook endpoint. Records every request; answers with `server.status`."""

    def do_POST(self):
        body = self.rfile.read(int(self.headers.get("Content-Length", 0)))
        self.server.received.append({"path": self.path, "headers": dict(self.headers), "body": json.loads(body)})
        self.send_response(self.server.status)
        self.end_headers()

    def log_message(self, *args):
        pass


@pytest.fixture(scope="session")
def webhook_receiver():
    server = ThreadingHTTPServer(("127.0.0.1", 0), Receiver)
    server.received, server.status = [], 200
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield server
    server.shutdown()


@pytest.fixture(scope="session")
def settings(database_url, redis_prefix, webhook_receiver, tmp_path_factory):
    tokens = tmp_path_factory.mktemp("tally") / "tokens.json"
    hook = f"http://127.0.0.1:{webhook_receiver.server_address[1]}/hooks"
    tokens.write_text(json.dumps({"tokens": TOKENS, "webhooks": {"hooked": hook}}))
    os.environ.update(DATABASE_URL=database_url, REDIS_URL=REDIS, TALLY_REDIS_PREFIX=redis_prefix,
                      TALLY_TOKENS_FILE=str(tokens))
    return config.load()


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@pytest.fixture(scope="session")
def base_url(settings):
    port = _free_port()
    server = uvicorn.Server(uvicorn.Config(create_app(settings), host="127.0.0.1", port=port, log_level="warning"))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    deadline = time.time() + 15
    while not server.started:
        if time.time() > deadline:
            pytest.exit("tally didn't start within 15 s", returncode=3)
        time.sleep(0.05)
    yield f"http://127.0.0.1:{port}"
    server.should_exit = True
    thread.join(5)


@pytest.fixture(scope="session")
def client(base_url):
    with httpx.Client(base_url=base_url, timeout=10) as c:
        yield c


def auth(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture(scope="session")
def treasury(client):
    """One admin-owned account per currency with a large overdraft: where test money comes from."""
    made = {}
    for currency in ("USD", "EUR", "GBP", "JPY", "KWD"):
        r = client.post("/accounts", headers=auth("admin-token"),
                        json={"currency": currency, "display_name": f"Treasury {currency}", "overdraft_limit": 10**11})
        assert r.status_code == 201, r.text
        made[currency] = r.json()["id"]
    return made


@pytest.fixture
def make_account(client):
    def make(token: str = "alice-token", currency: str = "USD", display_name: str = "Test account", **extra) -> str:
        r = client.post("/accounts", headers=auth(token), json={"currency": currency, "display_name": display_name, **extra})
        assert r.status_code == 201, r.text
        return r.json()["id"]
    return make


@pytest.fixture
def fund(client, treasury):
    def fund(account_id: str, amount: int, currency: str = "USD") -> dict:
        r = client.post("/transfers", headers=auth("admin-token"),
                        json={"from_account": treasury[currency], "to_account": account_id, "amount": amount})
        assert r.status_code == 201, r.text
        return r.json()
    return fund


@pytest.fixture
def db(database_url):
    with psycopg.connect(database_url, row_factory=dict_row, autocommit=True) as conn:
        yield conn


@pytest.fixture
def redis_client():
    r = redis.Redis.from_url(REDIS, decode_responses=True)
    yield r
    r.close()
