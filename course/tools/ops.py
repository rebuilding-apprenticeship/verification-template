"""Operations helpers for VER-09 (load) and VER-10 (migration): a database of production-like size,
the PR's tally running against it, and the load generator.

    python run.py run VER-09 seed            a database `tally_ver09` with ~1,000,000 ledger entries
    python run.py run VER-09 serve           the PR's tally on http://127.0.0.1:8089 against it
    python run.py run VER-09 load --rate 100 --duration 120   run VER-09/load/scenario.py
    python run.py run VER-09 test            the PR's own test suite (T=… for one file)

The seed is deterministic, so everyone's database has the same shape: 10,000 accounts and 500,000
transfers (two ledger entries each) over the last year. Half the payments go to 200 merchant accounts,
some much busier than others, as in production. VER-09/runs/seed.json lists the accounts with their
owner, token and entry counts. VER-10's snapshot and rehearsal are in rehearse.py.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import psycopg
from psycopg import sql

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "checks"))
from harness import tally as t  # noqa: E402

REPO = t.REPO
TOKENS = {"alice": "alice-token", "bob": "bob-token", "carol": "carol-token"}


def database_url(name: str) -> str:
    return t.database_url(name)


def recreate(name: str) -> str:
    t.check_services()
    with psycopg.connect(t.PG_ADMIN, autocommit=True) as conn:
        conn.execute(sql.SQL("DROP DATABASE IF EXISTS {} WITH (FORCE)").format(sql.Identifier(name)))
        conn.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(name)))
    return database_url(name)


def migrate(build: t.Build, url: str) -> None:
    r = subprocess.run(build.command("migrate"), cwd=build.root, env={**build.env(), "DATABASE_URL": url}, capture_output=True, text=True)
    if r.returncode != 0:
        raise SystemExit(f"migrate failed:\n{r.stderr[-2000:]}")


SEED_SQL = """
INSERT INTO accounts (id, owner, currency, display_name, overdraft_limit, created_at)
SELECT 'acc_s' || lpad(g::text, 5, '0'),
       (ARRAY['alice', 'bob', 'carol'])[1 + g %% 3],
       'USD',
       CASE WHEN g <= 200 THEN 'Merchant ' || g ELSE 'Customer ' || g END,
       CASE WHEN g <= 200 THEN 100000000 ELSE 0 END,
       now() - interval '400 days'
  FROM generate_series(1, %(accounts)s) g;

SELECT setseed(0.42);
CREATE TEMP TABLE seed_transfers AS
SELECT 'tr_s' || g AS id,
       'acc_s' || lpad((201 + floor(random() * (%(accounts)s - 200)))::int::text, 5, '0') AS from_account,
       -- Half the payments go to the 200 merchants, the busiest getting a few times the average,
       -- and the rest to customers. A year of history, so the last 30 days hold about a twelfth.
       CASE WHEN random() < 0.5
            THEN 'acc_s' || lpad((1 + floor(200 * power(random(), 1.3)))::int::text, 5, '0')
            ELSE 'acc_s' || lpad((201 + floor(random() * (%(accounts)s - 200)))::int::text, 5, '0') END AS to_account,
       (100 + floor(random() * 9900))::bigint AS amount,
       now() - random() * interval '365 days' AS created_at
  FROM generate_series(1, %(transfers)s) g;
DELETE FROM seed_transfers WHERE from_account = to_account;

INSERT INTO transfers (id, kind, from_account, to_account, amount, currency, reference, created_by, created_at)
SELECT id, 'transfer', from_account, to_account, amount, 'USD', NULL, 'seed', created_at FROM seed_transfers;
INSERT INTO ledger_entries (transfer_id, account_id, amount, created_at)
SELECT id, from_account, -amount, created_at FROM seed_transfers
UNION ALL
SELECT id, to_account, amount, created_at FROM seed_transfers;
ANALYZE;
"""


def seed(ex: str, build: t.Build, name: str, accounts: int = 10_000, transfers: int = 501_000) -> int:
    url = recreate(name)
    migrate(build, url)
    began = time.time()
    print(f"Seeding {name}: {accounts:,} accounts, {transfers:,} transfers (about a minute)…", flush=True)
    with psycopg.connect(url, autocommit=True) as conn:
        for statement in SEED_SQL.split(";\n"):
            if statement.strip():
                conn.execute(statement, {"accounts": accounts, "transfers": transfers})
        rows = conn.execute(
            "SELECT a.id, a.owner, count(e.id) FILTER (WHERE e.created_at > now() - interval '30 days') AS entries_30d, count(e.id) AS entries "
            "FROM accounts a LEFT JOIN ledger_entries e ON e.account_id = a.id GROUP BY a.id, a.owner ORDER BY a.id").fetchall()
        total = conn.execute("SELECT count(*) FROM ledger_entries").fetchone()[0]
    manifest = {"database": name, "seeded": datetime.now(timezone.utc).isoformat(timespec="seconds"), "ledger_entries": total,
                "accounts": [{"id": r[0], "owner": r[1], "token": TOKENS[r[1]], "entries_30d": r[2], "entries": r[3]} for r in rows]}
    out = REPO / ex / "runs" / "seed.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(manifest))
    counts = sorted(a["entries_30d"] for a in manifest["accounts"])
    print(f"Done in {time.time() - began:.0f} s: {total:,} ledger entries. Entries per account in the last 30 days: "
          f"median {counts[len(counts) // 2]}, 99th percentile {counts[int(len(counts) * 0.99)]}, max {counts[-1]}.")
    print(f"Accounts are listed in {out.relative_to(REPO)} (your scenario gets them as ctx.accounts).")
    return 0


PORT = 8089  # not 8080, which other things on a laptop often hold


def serve(ex: str, build: t.Build, name: str, port: int = PORT, extra: dict | None = None) -> int:
    t.check_services()
    tokens = REPO / ex / "runs" / "tokens.json"
    tokens.parent.mkdir(parents=True, exist_ok=True)
    tokens.write_text(json.dumps({"tokens": t.TOKENS, "webhooks": {}}))
    env = {**build.env(), "DATABASE_URL": database_url(name), "REDIS_URL": t.REDIS_URL, "TALLY_REDIS_PREFIX": f"{name}:",
           "TALLY_TOKENS_FILE": str(tokens), "TALLY_RATE_LIMIT_PER_MINUTE": "100000000", **(extra or {})}
    pid = REPO / ex / "runs" / "server.pid"
    pid.parent.mkdir(parents=True, exist_ok=True)
    print(f"tally ({build.root.relative_to(REPO)}) on http://127.0.0.1:{port} against {name}; Ctrl-C to stop. Rate limit off.")
    proc = subprocess.Popen(build.command("serve", "--port", str(port)), cwd=build.root, env=env)
    pid.write_text(str(proc.pid))
    try:
        return proc.wait()
    except KeyboardInterrupt:
        proc.terminate()
        return proc.wait()
    finally:
        pid.unlink(missing_ok=True)


def load(ex: str, build: t.Build, name: str, args: list[str]) -> int:
    scenario = REPO / ex / "load" / "scenario.py"
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    out = REPO / ex / "runs" / f"run-{stamp}.json"
    if "--url" not in args:
        args = ["--url", f"http://127.0.0.1:{PORT}", *args]
    cmd = [sys.executable, str(REPO / "course" / "tools" / "loadgen.py"), "--scenario", str(scenario), "--seed", str(REPO / ex / "runs" / "seed.json"),
           "--database-url", database_url(name), "--pid-file", str(REPO / ex / "runs" / "server.pid"),
           "--build", str(build.root.relative_to(REPO)), "--out", str(out), *args]
    return subprocess.run(cmd).returncode
