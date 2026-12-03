"""VER-10: rehearse the PR's migration the way production will run it.

    python run.py run VER-10 snapshot     a database `tally_ver10` the way production is today: tally as it
                                         was before the PR, with 300,000 accounts and realistic names
    python run.py run VER-10 rehearse     the deploy, against that snapshot: the version from before the PR
                                         keeps opening and reading accounts (as it will during the rolling
                                         deploy) while the PR's `migrate` and then `backfill-names` run
    python run.py run VER-10 test         the PR's own test suite (T=… for one file)

The rehearsal watches Postgres's locks on `accounts` every 10 ms and times every request the old
version makes. It prints what it saw and writes VER-10/rehearsal/run-<time>.json, which your report
quotes. Then look at the data yourself: it prints a `psql` command for the snapshot. A rehearsal
changes the snapshot, so take a new one before rehearsing again.
"""

from __future__ import annotations

import json
import random
import subprocess
import threading
import time
from datetime import datetime, timezone

import psycopg

import ops
from ops import t

DB = "tally_ver10"
OUT = t.REPO / "VER-10" / "rehearsal"
OLD_INSERT = ("INSERT INTO accounts (id, owner, currency, display_name, overdraft_limit, created_at) "
              "VALUES (%s, %s, %s, %s, %s, %s)")

# Names as people type them. Most are two ordinary words; some aren't, as in any real customer base.
SNAPSHOT_SQL = """
SELECT setseed(0.42);
INSERT INTO accounts (id, owner, currency, display_name, overdraft_limit, created_at)
SELECT 'acc_s' || lpad(g::text, 6, '0'),
       (ARRAY['alice', 'bob', 'carol'])[1 + g %% 3],
       'USD',
       CASE
         WHEN g %% 100 < 80 THEN f || ' ' || l
         WHEN g %% 100 < 86 THEN f                                   -- one name only
         WHEN g %% 100 < 91 THEN f || ' ' || m || ' ' || l           -- three or more words
         WHEN g %% 100 < 95 THEN f || chr(160) || l                  -- a non-breaking space (typed on a phone, pasted)
         WHEN g %% 100 < 97 THEN f || '  ' || l                      -- two spaces
         ELSE (ARRAY['王芳', '김민준', 'Nguyễn Thị Lan', 'Ó Súilleabháin Aoife', 'Murugan'])[1 + g %% 5]
       END,
       0,
       now() - (g || ' minutes')::interval
  FROM (SELECT g,
               (ARRAY['Ana', 'Ravi', 'Priya', 'Jean-Luc', 'María José', 'Kwame', 'Lakshmi', 'Tomás', 'Mei', 'Arjun'])[1 + floor(random() * 10)::int] AS f,
               (ARRAY['Lima', 'Iyer', 'Okafor', 'de la Cruz', 'Carreño', 'O''Brien', 'Nair', 'Smith', 'Chen', 'Kowalski'])[1 + floor(random() * 10)::int] AS l,
               (ARRAY['Kumar', 'Elena', 'van', 'Abena'])[1 + floor(random() * 4)::int] AS m
          FROM generate_series(1, %(n)s) g) s;
ANALYZE accounts;
"""


def snapshot(args: list[str]) -> int:
    n = int(args[args.index("--accounts") + 1]) if "--accounts" in args else 300_000
    url = ops.recreate(DB)
    base = t.shipped(_variant())
    ops.migrate(base, url)  # the schema as it is today, before the PR
    began = time.time()
    print(f"Snapshot {DB}: tally before the PR, {n:,} accounts (about 20 s)…", flush=True)
    with psycopg.connect(url, autocommit=True) as conn:
        for statement in SNAPSHOT_SQL.split(";\n"):
            if statement.strip():
                conn.execute(statement, {"n": n})
        rows = conn.execute("SELECT count(*) FROM accounts").fetchone()[0]
    print(f"Done in {time.time() - began:.0f} s: {rows:,} accounts. Next: python run.py run VER-10 rehearse")
    return 0


def _variant() -> str:
    v = t.REPO / "VER-10" / "VARIANT"
    return v.read_text().strip() if v.exists() else "py"


class OldVersion:
    """The version from before the PR, still serving during the rollout: opens and reads accounts."""

    def __init__(self, url: str, ids: list[str]):
        self.url, self.ids = url, ids
        self.stop = threading.Event()
        self.writes: list[float] = []
        self.reads: list[float] = []
        self.write_errors: list[str] = []
        self.read_errors: list[str] = []

    def write_loop(self):
        with psycopg.connect(self.url, autocommit=True) as conn:
            n = 0
            while not self.stop.is_set():
                n += 1
                t0 = time.perf_counter()
                try:
                    conn.execute(OLD_INSERT, (f"acc_old{n:06d}{random.randrange(10**6)}", "alice", "USD", "Old Version",
                                              0, datetime.now(timezone.utc)))
                    self.writes.append((time.perf_counter() - t0) * 1000)
                except psycopg.Error as e:
                    self.write_errors.append(str(e).splitlines()[0][:200])
                time.sleep(0.02)

    def read_loop(self):
        # Without server-side prepared statements, as the old version's TypeScript build reads. (With them,
        # a prepared SELECT * fails once any column is added: worth knowing, but not what this PR is about.)
        with psycopg.connect(self.url, autocommit=True, prepare_threshold=None) as conn:
            while not self.stop.is_set():
                t0 = time.perf_counter()
                try:
                    conn.execute("SELECT * FROM accounts WHERE id = %s", (random.choice(self.ids),)).fetchone()
                    self.reads.append((time.perf_counter() - t0) * 1000)
                except psycopg.Error as e:
                    self.read_errors.append(str(e).splitlines()[0][:200])
                time.sleep(0.01)


class LockWatch:
    """Every 10 ms: which locks other sessions hold on accounts. Records the longest stretch of each."""

    def __init__(self, url: str):
        self.url = url
        self.stop = threading.Event()
        self.longest: dict[str, float] = {}

    def loop(self):
        since: dict[str, float] = {}
        with psycopg.connect(self.url, autocommit=True) as conn:
            while not self.stop.is_set():
                now = time.perf_counter()
                held = {m for (m,) in conn.execute(
                    "SELECT l.mode FROM pg_locks l JOIN pg_class c ON c.oid = l.relation "
                    "WHERE c.relname = 'accounts' AND l.granted AND l.pid <> pg_backend_pid()")}
                for m in held:
                    since.setdefault(m, now)
                    self.longest[m] = max(self.longest.get(m, 0), (now - since[m]) * 1000)
                for m in set(since) - held:
                    del since[m]
                time.sleep(0.01)


def _step(build: t.Build, url: str, *args: str) -> dict:
    t0 = time.time()
    p = subprocess.run(build.command(*args), cwd=build.root, env={**build.env(), "DATABASE_URL": url},
                       capture_output=True, text=True, timeout=3600)
    return {"exit": p.returncode, "seconds": round(time.time() - t0, 2), "output": (p.stdout + p.stderr).strip()[-800:]}


def _pct(values: list[float], p: float) -> float | None:
    if not values:
        return None
    s = sorted(values)
    return round(s[min(len(s) - 1, int(p / 100 * len(s)))], 1)


def rehearse(variant: str, build: t.Build, args: list[str]) -> int:
    t.check_services()
    url = ops.database_url(DB)
    try:
        with psycopg.connect(url, autocommit=True) as conn:
            accounts = conn.execute("SELECT count(*) FROM accounts").fetchone()[0]
            ids = [r[0] for r in conn.execute("SELECT id FROM accounts ORDER BY random() LIMIT 2000")]
            applied = {r[0] for r in conn.execute("SELECT version FROM schema_migrations")}
    except psycopg.OperationalError:
        raise SystemExit(f"No snapshot yet. Run: python run.py run VER-10 snapshot") from None
    if any(v.startswith(("002", "003")) for v in applied):
        raise SystemExit("This snapshot has already been migrated by a rehearsal. Take a new one: python run.py run VER-10 snapshot")

    old, locks = OldVersion(url, ids), LockWatch(url)
    threads = [threading.Thread(target=f, daemon=True) for f in (old.write_loop, old.read_loop, locks.loop)]
    print(f"Rehearsing on {accounts:,} accounts: the old version keeps serving while the PR's migrate and backfill run…", flush=True)
    for th in threads:
        th.start()
    time.sleep(2)  # a baseline before the deploy starts
    migrate = _step(build, url, "migrate")
    print(f"  migrate        exit {migrate['exit']} in {migrate['seconds']} s", flush=True)
    backfill = _step(build, url, "backfill-names") if migrate["exit"] == 0 else {"exit": None, "seconds": 0, "output": "not run: migrate failed"}
    print(f"  backfill-names exit {backfill['exit']} in {backfill['seconds']} s", flush=True)
    time.sleep(3)  # the old version is still serving after the deploy, until the rollout reaches every server
    old.stop.set()
    locks.stop.set()
    for th in threads:
        th.join(timeout=5)

    with psycopg.connect(url, autocommit=True) as conn:
        cols = {r[0] for r in conn.execute("SELECT column_name FROM information_schema.columns WHERE table_name = 'accounts'")}
        after = {"accounts": conn.execute("SELECT count(*) FROM accounts").fetchone()[0]}
        if {"first_name", "last_name"} <= cols:
            after.update(dict(zip(("first_name_null", "last_name_empty"), conn.execute(
                "SELECT count(*) FILTER (WHERE first_name IS NULL), count(*) FILTER (WHERE last_name = '') FROM accounts").fetchone())))
    result = {
        "tool": "ver-rehearse", "at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "build": str(build.root.relative_to(t.REPO)), "accounts": accounts,
        "migrate": migrate, "backfill": backfill,
        "locks_longest_ms": {m: round(v) for m, v in sorted(locks.longest.items())},
        "old_version": {"writes": len(old.writes), "write_errors": len(old.write_errors), "write_error_examples": sorted(set(old.write_errors))[:3],
                        "write_p99_ms": _pct(old.writes, 99), "write_max_ms": _pct(old.writes, 100),
                        "reads": len(old.reads), "read_errors": len(old.read_errors), "read_error_examples": sorted(set(old.read_errors))[:3],
                        "read_max_ms": _pct(old.reads, 100)},
        "after": after,
    }
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / f"run-{datetime.now().strftime('%Y%m%d-%H%M%S')}.json"
    path.write_text(json.dumps(result, indent=1) + "\n")
    o = result["old_version"]
    print(f"  locks on accounts (longest held): " + ", ".join(f"{m} {ms} ms" for m, ms in result["locks_longest_ms"].items()))
    print(f"  old version: {o['writes']} account openings ({o['write_errors']} failed, slowest {o['write_max_ms']} ms), "
          f"{o['reads']} reads ({o['read_errors']} failed, slowest {o['read_max_ms']} ms)")
    for e in o["write_error_examples"] + o["read_error_examples"]:
        print(f"    failed: {e}")
    print(f"  after: {after}")
    print(f"Wrote {path.relative_to(t.REPO)}. Look at the data yourself: psql \"{url}\"")
    return 0
