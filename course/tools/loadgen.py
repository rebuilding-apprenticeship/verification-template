"""A small open-model load generator, for VER-09 (k6 isn't needed).

    python run.py run VER-09 load --rate 100 --duration 120
    uv run --project course/checks python course/tools/loadgen.py --url http://127.0.0.1:8080 --scenario VER-09/load/scenario.py \
        --rate 100 --duration 120 [--database-url …] [--pid-file …] [--out run.json]

Open model: request i is due at start + i / rate, whether or not earlier requests have finished,
which is how real users arrive. The achieved rate counts requests the generator started on time or
had to drop because 2,000 were already waiting (a service that stops answering), not only those
that finished. If the generator can't send a request within 50 ms of when it was
due, that start is counted as *late*; many late starts mean the generator, not the service, was the
limit, and the run doesn't show what you think it shows.

The scenario is a Python file you write. It defines:

    def next_request(i, ctx):   -> {"name": "statement", "method": "GET", "path": "/accounts/…", "token": "alice-token"}
                                   (optional: "json": {...} for a body)
    def setup(ctx):             optional, called once before the run

ctx.accounts is the seeded accounts (from VER-09/runs/seed.json: id, owner, token, entries_30d),
ctx.random a seeded random.Random, and ctx.state a dict for your own use.

While it runs, it samples once a second: from Postgres (connections to the database, how many are
active, reads of the accounts table) and the server's memory (from --pid-file). It prints a summary
every ten seconds and writes everything to --out as JSON: latency percentiles overall, per request
name and per ten-second window, errors by status, achieved rate, late starts, and the samples.
"""

from __future__ import annotations

import argparse
import asyncio
import importlib.util
import json
import random
import statistics
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace

import httpx
import psycopg

LATE_MS = 50
MAX_IN_FLIGHT = 2000


def pct(values: list[float], p: float) -> float | None:
    if not values:
        return None
    s = sorted(values)
    k = min(len(s) - 1, max(0, int(round(p / 100 * len(s) + 0.5)) - 1))
    return round(s[k], 2)


def load_scenario(path: Path):
    spec = importlib.util.spec_from_file_location("scenario", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    if not hasattr(mod, "next_request"):
        raise SystemExit(f"{path} must define next_request(i, ctx). See the docstring at the top of course/tools/loadgen.py.")
    return mod


class Sampler:
    def __init__(self, database_url: str | None, pid_file: Path | None):
        self.database_url, self.pid_file = database_url, pid_file
        self.samples: list[dict] = []
        self.conn = None
        if database_url:
            try:
                self.conn = psycopg.connect(database_url, autocommit=True)
            except psycopg.Error as e:
                print(f"(no database samples: {str(e).splitlines()[0]})")

    def sample(self, t: float) -> None:
        s: dict = {"t": round(t, 1)}
        if self.conn:
            try:
                row = self.conn.execute(
                    "SELECT count(*), count(*) FILTER (WHERE state = 'active'), count(*) FILTER (WHERE state LIKE 'idle in transaction%%') "
                    "FROM pg_stat_activity WHERE datname = current_database() AND pid <> pg_backend_pid()").fetchone()
                s["db_connections"], s["db_active"], s["db_idle_in_transaction"] = row
                reads = self.conn.execute("SELECT COALESCE(seq_scan, 0) + COALESCE(idx_scan, 0) FROM pg_stat_user_tables WHERE relname = 'accounts'").fetchone()
                s["accounts_reads_total"] = reads[0] if reads else None
            except psycopg.Error:
                pass
        if self.pid_file and self.pid_file.exists():
            try:
                rss = subprocess.run(["ps", "-o", "rss=", "-p", self.pid_file.read_text().strip()], capture_output=True, text=True).stdout.strip()
                s["server_rss_mb"] = round(int(rss) / 1024, 1) if rss else None
            except (ValueError, OSError):
                pass
        self.samples.append(s)

    def database_size(self) -> dict:
        if not self.conn:
            return {}
        try:
            entries = self.conn.execute("SELECT count(*) FROM ledger_entries").fetchone()[0]
            accounts = self.conn.execute("SELECT count(*) FROM accounts").fetchone()[0]
            return {"ledger_entries": entries, "accounts": accounts}
        except psycopg.Error:
            return {}


async def run(args) -> dict:
    scenario = load_scenario(Path(args.scenario))
    seed = json.loads(Path(args.seed).read_text()) if args.seed and Path(args.seed).exists() else {"accounts": []}
    ctx = SimpleNamespace(accounts=seed.get("accounts", []), random=random.Random(args.random_seed), state={})
    if hasattr(scenario, "setup"):
        scenario.setup(ctx)
    sampler = Sampler(args.database_url, Path(args.pid_file) if args.pid_file else None)
    size = sampler.database_size()
    total = int(args.rate * args.duration)
    results: list[tuple[float, str, int, float]] = []  # (due offset, name, status, latency ms)
    late: list[float] = []
    in_flight = 0
    dropped = 0
    sent = 0
    limits = httpx.Limits(max_connections=args.connections, max_keepalive_connections=args.connections)
    # Requests wait for a connection here, not inside httpx: httpx's pool gets slower the more requests
    # queue in it, and a service that stops answering would make the generator the bottleneck.
    free = asyncio.Semaphore(args.connections)
    async with httpx.AsyncClient(base_url=args.url, timeout=args.timeout, limits=limits) as client:

        async def one(i: int, due: float, req: dict):
            nonlocal in_flight
            headers = dict(req.get("headers") or {})
            if req.get("token"):
                headers["Authorization"] = f"Bearer {req['token']}"
            began = time.perf_counter()
            try:
                # One deadline for the whole request, waiting for a connection included: httpx's own
                # timeout applies to each stage separately, so a stuck service could hold a request far longer.
                async def send():
                    async with free:
                        return await client.request(req.get("method", "GET"), req["path"], headers=headers, json=req.get("json"))
                r = await asyncio.wait_for(send(), args.timeout)
                status = r.status_code
            except (httpx.TimeoutException, asyncio.TimeoutError):
                status = 0
            except httpx.HTTPError:
                status = -1
            results.append((due, req.get("name", req["path"].split("?")[0]), status, (time.perf_counter() - began) * 1000))
            in_flight -= 1

        async def sample_loop(t0: float):
            next_print = 10
            while True:
                now = time.perf_counter() - t0
                await asyncio.to_thread(sampler.sample, now)
                if now >= next_print:
                    window = [r for r in results if now - 10 <= r[0] < now]
                    lat = [r[3] for r in window]
                    errs = sum(1 for r in window if not 200 <= r[2] < 400)
                    last = sampler.samples[-1]
                    print(f"  {now:6.0f}s  {len(window) / 10:6.1f} req/s  p50 {pct(lat, 50) or 0:7.1f} ms  p99 {pct(lat, 99) or 0:7.1f} ms  "
                          f"errors {errs:4d}  in flight {in_flight:4d}  db conns {last.get('db_connections', '-')}", flush=True)
                    next_print += 10
                await asyncio.sleep(1)

        t0 = time.perf_counter()
        sampler_task = asyncio.create_task(sample_loop(t0))
        tasks = set()
        for i in range(total):
            due = i / args.rate
            delay = t0 + due - time.perf_counter()
            if delay > 0:
                await asyncio.sleep(delay)
            lag = (time.perf_counter() - t0 - due) * 1000
            if lag > LATE_MS:
                late.append(lag)
            if in_flight >= MAX_IN_FLIGHT:
                dropped += 1
                continue
            in_flight += 1
            sent += 1
            task = asyncio.create_task(one(i, due, scenario.next_request(i, ctx)))
            tasks.add(task)
            task.add_done_callback(tasks.discard)
        sent_for = time.perf_counter() - t0
        if tasks:
            await asyncio.wait(tasks, timeout=args.timeout + 5)
        sampler_task.cancel()

    lat = [r[3] for r in results]
    ok = [r for r in results if 200 <= r[2] < 400]
    by_name: dict[str, list[float]] = {}
    for r in results:
        by_name.setdefault(r[1], []).append(r[3])
    windows = []
    for w in range(0, int(args.duration), 10):
        rs = [r for r in results if w <= r[0] < w + 10]
        ss = [s for s in sampler.samples if w <= s["t"] < w + 10]
        reads = [s.get("accounts_reads_total") for s in ss if s.get("accounts_reads_total") is not None]
        windows.append({
            "t": w, "requests": len(rs), "rps": round(len(rs) / 10, 1),
            "p50_ms": pct([r[3] for r in rs], 50), "p99_ms": pct([r[3] for r in rs], 99),
            "errors": sum(1 for r in rs if not 200 <= r[2] < 400),
            "db_connections_max": max((s.get("db_connections") or 0 for s in ss), default=None),
            "db_idle_in_transaction_max": max((s.get("db_idle_in_transaction") or 0 for s in ss), default=None),
            "accounts_reads_per_s": round((reads[-1] - reads[0]) / max(len(reads) - 1, 1), 1) if len(reads) > 1 else None,
            "server_rss_mb": ss[-1].get("server_rss_mb") if ss else None,
        })
    errors: dict[str, int] = {}
    for r in results:
        if not 200 <= r[2] < 400:
            key = {0: "timeout", -1: "connection error"}.get(r[2], str(r[2]))
            errors[key] = errors.get(key, 0) + 1
    return {
        "tool": "ver-loadgen", "version": 1, "started": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "url": args.url, "scenario": str(args.scenario), "target_rate": args.rate, "duration_s": args.duration,
        "requests": len(results), "sent": sent, "achieved_rate": round((sent + dropped) / max(sent_for, 1e-9), 1),
        "late_starts": len(late), "late_p99_ms": pct(late, 99), "dropped": dropped,
        "ok": len(ok), "errors": errors,
        "latency_ms": {"p50": pct(lat, 50), "p95": pct(lat, 95), "p99": pct(lat, 99), "max": round(max(lat), 1) if lat else None,
                       "mean": round(statistics.mean(lat), 1) if lat else None},
        "by_name": {n: {"requests": len(v), "p50": pct(v, 50), "p99": pct(v, 99)} for n, v in sorted(by_name.items())},
        "windows": windows, "samples": sampler.samples, "database": size, "build": args.build,
    }


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--url", default="http://127.0.0.1:8080")
    p.add_argument("--scenario", required=True)
    p.add_argument("--rate", type=float, default=50, help="requests per second (open model)")
    p.add_argument("--duration", type=float, default=60, help="seconds")
    p.add_argument("--connections", type=int, default=200, help="most HTTP connections the generator keeps open")
    p.add_argument("--timeout", type=float, default=2, help="seconds before a request counts as a timeout (the whole request)")
    p.add_argument("--seed", default="", help="the seed manifest (accounts) for ctx.accounts")
    p.add_argument("--random-seed", type=int, default=1)
    p.add_argument("--database-url", default="")
    p.add_argument("--pid-file", default="")
    p.add_argument("--build", default="")
    p.add_argument("--out", default="")
    p.add_argument("--slo-p99", type=float, default=0, help="print whether the run met this p99 in ms")
    a = p.parse_args()
    print(f"loadgen: {a.rate:g} req/s for {a.duration:g} s against {a.url} ({a.scenario})", flush=True)
    result = asyncio.run(run(a))
    lat = result["latency_ms"]
    print(f"\n{result['requests']} requests, {result['achieved_rate']} req/s achieved (target {a.rate:g}); "
          f"p50 {lat['p50']} ms, p95 {lat['p95']} ms, p99 {lat['p99']} ms, max {lat['max']} ms; errors {result['errors'] or 'none'}")
    if result["late_starts"] > 0.01 * max(result["requests"], 1):
        print(f"WARNING: {result['late_starts']} requests started more than {LATE_MS} ms late: the generator was a bottleneck. Lower the rate or the work in your scenario.")
    if a.slo_p99:
        print(f"p99 {'meets' if (lat['p99'] or 1e9) <= a.slo_p99 else 'MISSES'} the {a.slo_p99:g} ms target")
    if a.out:
        Path(a.out).parent.mkdir(parents=True, exist_ok=True)
        Path(a.out).write_text(json.dumps(result, indent=1))
        print(f"wrote {a.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
