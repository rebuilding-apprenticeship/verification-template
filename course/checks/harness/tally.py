"""Run a build of tally from outside: its HTTP API, its worker, and its own test runner.

A *build* is a directory holding tally's source in one language (py or ts): the shipped
`tally/py`, a pull request you materialised under `VER-03/`, or a temporary copy the checks
made. Everything here drives the build as a separate process. Nothing imports its code.

Postgres and Redis come from TALLY_TEST_POSTGRES and TALLY_TEST_REDIS (defaults: the ones a
codespace runs, and README.md's local setup). Each Instance gets its own database and its own Redis key prefix.
"""

from __future__ import annotations

import glob
import json
import os
import re
import secrets
import shutil
import signal
import socket
import subprocess
import threading
import time
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import httpx
import psycopg
import redis
from psycopg import sql
from psycopg.rows import dict_row

REPO = Path(__file__).resolve().parents[3]  # course/checks/harness/ -> the repository
TALLY = REPO / "tally"
PG_ADMIN = os.environ.get("TALLY_TEST_POSTGRES", "postgresql://postgres:postgres@localhost:5432/postgres")
REDIS_URL = os.environ.get("TALLY_TEST_REDIS", "redis://localhost:6379/0")

TOKENS = {
    "alice-token": {"owner": "alice", "role": "user"},
    "bob-token": {"owner": "bob", "role": "user"},
    "carol-token": {"owner": "carol", "role": "user"},
    "hooked-token": {"owner": "hooked", "role": "user"},
    "support-token": {"owner": "helpdesk", "role": "support"},
    "admin-token": {"owner": "ops", "role": "admin"},
}
CURRENCIES = ("USD", "EUR", "GBP", "JPY", "KWD")


class Unavailable(Exception):
    """Something the checks need isn't there: Postgres, Redis, Node, or `python run.py setup`."""


# --- toolchains ----------------------------------------------------------------------------------

def tally_python() -> str:
    exe = TALLY / "py" / ".venv" / "bin" / "python"
    if not exe.exists():
        raise Unavailable("tally's Python environment isn't installed.\nFix: run `python run.py setup` (it runs uv sync in tally/py).")
    return str(exe)


def node() -> str:
    exe = shutil.which(os.environ.get("NODE") or "node")
    if not exe:
        raise Unavailable("Can't find Node. The TypeScript variant needs Node 22 or newer (or set NODE=/path/to/node).")
    out = subprocess.run([exe, "--version"], capture_output=True, text=True).stdout.strip()
    m = re.match(r"v(\d+)", out)
    if not m or int(m.group(1)) < 22:
        raise Unavailable(f"Node {out or '?'} is too old: tally's TypeScript variant needs Node 22+. Set NODE=/path/to/node.")
    if not (TALLY / "ts" / "node_modules").is_dir():
        raise Unavailable("tally's TypeScript dependencies aren't installed.\nFix: run `python run.py setup` (it runs npm ci in tally/ts).")
    return exe


def check_services() -> None:
    try:
        with psycopg.connect(PG_ADMIN, connect_timeout=3):
            pass
    except psycopg.OperationalError as e:
        raise Unavailable(
            f"Postgres isn't reachable at {PG_ADMIN}.\nFix: start Postgres (README.md, 'Setup'; `python run.py doctor` checks it), or point TALLY_TEST_POSTGRES "
            f"at a Postgres you can create databases on.\n({str(e).strip().splitlines()[0]})"
        ) from None
    try:
        redis.Redis.from_url(REDIS_URL, socket_connect_timeout=3).ping()
    except redis.RedisError as e:
        raise Unavailable(f"Redis isn't reachable at {REDIS_URL}.\nFix: start Redis (README.md, 'Setup'; `python run.py doctor` checks it), or set TALLY_TEST_REDIS.\n({e})") from None


@dataclass(frozen=True)
class Build:
    variant: str  # "py" or "ts"
    root: Path

    def command(self, *args: str) -> list[str]:
        if self.variant == "py":
            return [tally_python(), "-m", "tally", *args]
        return [node(), "--experimental-strip-types", "--no-warnings", "src/main.ts", *args]

    def env(self) -> dict[str, str]:
        e = dict(os.environ)
        if self.variant == "py":
            e["PYTHONPATH"] = str(self.root)
        e["TALLY_TEST_POSTGRES"], e["TALLY_TEST_REDIS"] = PG_ADMIN, REDIS_URL
        e["TALLY_BASE"] = str(TALLY / self.variant)  # tally before any PR (VER-10's helpers migrate with it)
        return e


def shipped(variant: str) -> Build:
    return Build(variant, TALLY / variant)


def copy_build(src: Build, dest: Path) -> Build:
    """A throwaway copy of a build (to patch). Dependencies are shared, not copied."""
    ignore = shutil.ignore_patterns(".venv", "node_modules", "__pycache__", ".pytest_cache")
    shutil.copytree(src.root, dest, ignore=ignore, symlinks=True)
    if src.variant == "ts":
        (dest / "node_modules").symlink_to(TALLY / "ts" / "node_modules")
    return Build(src.variant, dest)


# --- databases -----------------------------------------------------------------------------------

def create_database() -> str:
    name = f"tally_chk_{secrets.token_hex(5)}"
    with psycopg.connect(PG_ADMIN, autocommit=True) as conn:
        conn.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(name)))
    return name


def remove_database(name: str) -> None:
    """Remove a database this module created (names always start tally_chk_)."""
    assert name.startswith("tally_chk_")
    with psycopg.connect(PG_ADMIN, autocommit=True) as conn:
        conn.execute(sql.SQL("DROP DATABASE IF EXISTS {} WITH (FORCE)").format(sql.Identifier(name)))


def database_url(name: str) -> str:
    return psycopg.conninfo.make_conninfo(PG_ADMIN, dbname=name)


# --- a webhook receiver --------------------------------------------------------------------------

class _Hook(BaseHTTPRequestHandler):
    def do_POST(self):
        body = self.rfile.read(int(self.headers.get("Content-Length", 0)))
        with self.server.lock:
            self.server.received.append({"path": self.path, "headers": dict(self.headers), "body": json.loads(body or b"null")})
            status = self.server.statuses.pop(0) if self.server.statuses else self.server.status
        self.send_response(status)
        self.end_headers()

    def log_message(self, *args):
        pass


class Receiver:
    """A webhook endpoint on a free port. `status` is the default answer; `statuses` a queue of answers."""

    def __init__(self):
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), _Hook)
        self.server.received, self.server.status, self.server.statuses = [], 200, []
        self.server.lock = threading.Lock()
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    @property
    def url(self) -> str:
        return f"http://127.0.0.1:{self.server.server_address[1]}/hooks"

    @property
    def received(self) -> list[dict]:
        return self.server.received

    def answer(self, status: int, *queue: int) -> None:
        self.server.status, self.server.statuses[:] = status, list(queue)

    def close(self) -> None:
        self.server.shutdown()


# --- a running instance --------------------------------------------------------------------------

def stop_group(proc: subprocess.Popen) -> None:
    """Stop a process started with start_new_session=True, and anything it started (just it, on Windows)."""
    if os.name == "nt":
        proc.terminate()
        try:
            proc.wait(5)
        except subprocess.TimeoutExpired:
            proc.kill()
        return
    os.killpg(proc.pid, signal.SIGTERM)
    try:
        proc.wait(5)
    except subprocess.TimeoutExpired:
        os.killpg(proc.pid, signal.SIGKILL)


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@dataclass
class Instance:
    build: Build
    workdir: Path
    settings: dict[str, str] = field(default_factory=dict)  # extra env, e.g. TALLY_RATE_LIMIT_PER_MINUTE
    db_name: str = ""
    prefix: str = ""
    port: int = 0
    receiver: Receiver | None = None
    proc: subprocess.Popen | None = None
    http: httpx.Client | None = None
    _treasury: dict[str, str] = field(default_factory=dict)

    def start(self) -> "Instance":
        check_services()
        self.workdir.mkdir(parents=True, exist_ok=True)
        self.db_name, self.prefix, self.port = create_database(), f"chk-{secrets.token_hex(4)}:", free_port()
        self.receiver = Receiver()
        tokens = self.workdir / "tokens.json"
        tokens.write_text(json.dumps({"tokens": TOKENS, "webhooks": {"hooked": self.receiver.url}}))
        self.env = {**self.build.env(), "DATABASE_URL": database_url(self.db_name), "REDIS_URL": REDIS_URL,
                    "TALLY_REDIS_PREFIX": self.prefix, "TALLY_TOKENS_FILE": str(tokens), "PORT": str(self.port),
                    "TALLY_RATE_LIMIT_PER_MINUTE": "100000", **self.settings}
        self.log = self.workdir / "server.log"
        self.proc = subprocess.Popen(self.build.command("serve", "--port", str(self.port)), cwd=self.build.root,
                                     env=self.env, stdout=open(self.log, "ab"), stderr=subprocess.STDOUT, start_new_session=True)
        self.http = httpx.Client(base_url=f"http://127.0.0.1:{self.port}", timeout=30)
        deadline = time.time() + 30
        while True:
            if self.proc.poll() is not None:
                raise AssertionError(f"tally ({self.build.variant}, {self.build.root}) exited with code {self.proc.returncode} while starting.\n{self.log_tail()}")
            try:
                if self.http.get("/healthz").status_code == 200:
                    return self
            except httpx.HTTPError:
                pass
            if time.time() > deadline:
                raise AssertionError(f"tally didn't answer /healthz within 30 s.\n{self.log_tail()}")
            time.sleep(0.1)

    def log_tail(self, n: int = 30) -> str:
        try:
            return "\n".join(self.log.read_text(errors="replace").splitlines()[-n:]) or "(no output)"
        except FileNotFoundError:
            return "(no output)"

    def stop(self) -> None:
        if self.http:
            self.http.close()
        if self.proc and self.proc.poll() is None:
            stop_group(self.proc)
        if self.receiver:
            self.receiver.close()
        if self.db_name:
            remove_database(self.db_name)
        if self.prefix:
            r = redis.Redis.from_url(REDIS_URL)
            for key in r.scan_iter(f"{self.prefix}*"):
                r.delete(key)
            r.close()

    # -- HTTP --

    def request(self, method: str, path: str, token: str | None = None, json=None, headers=None, params=None) -> httpx.Response:
        h = dict(headers or {})
        if token:
            h["Authorization"] = f"Bearer {token}"
        return self.http.request(method, path, json=json, headers=h, params=params)

    def get(self, path, token=None, **kw):
        return self.request("GET", path, token, **kw)

    def post(self, path, token=None, json=None, **kw):
        return self.request("POST", path, token, json=json, **kw)

    def account(self, token: str = "alice-token", currency: str = "USD", display_name: str = "Test account", **extra) -> str:
        r = self.post("/accounts", token, {"currency": currency, "display_name": display_name, **extra})
        assert r.status_code == 201, f"creating an account failed: {r.status_code} {r.text}"
        return r.json()["id"]

    def treasury(self, currency: str = "USD") -> str:
        if currency not in self._treasury:
            self._treasury[currency] = self.account("admin-token", currency, f"Treasury {currency}", overdraft_limit=10**11)
        return self._treasury[currency]

    def fund(self, account_id: str, amount: int, currency: str = "USD") -> dict:
        r = self.post("/transfers", "admin-token", {"from_account": self.treasury(currency), "to_account": account_id, "amount": amount})
        assert r.status_code == 201, f"funding failed: {r.status_code} {r.text}"
        return r.json()

    def transfer(self, token: str, from_account: str, to_account: str, amount, key: str | None = None, **extra) -> httpx.Response:
        headers = {"Idempotency-Key": key} if key else None
        return self.post("/transfers", token, {"from_account": from_account, "to_account": to_account, "amount": amount, **extra}, headers=headers)

    def balance(self, account_id: str, token: str = "admin-token") -> int:
        r = self.get(f"/accounts/{account_id}/balance", token)
        assert r.status_code == 200, f"reading a balance failed: {r.status_code} {r.text}"
        return r.json()["balance"]

    def statement(self, account_id: str, token: str = "admin-token", **params) -> httpx.Response:
        return self.get(f"/accounts/{account_id}/statement", token, params={k.rstrip("_"): v for k, v in params.items()})

    # -- worker and database --

    def worker(self, now: str | None = None) -> dict:
        args = ["worker", "--once"] + (["--now", now] if now else [])
        r = subprocess.run(self.build.command(*args), cwd=self.build.root, env=self.env, capture_output=True, text=True, timeout=60)
        if r.returncode != 0:
            raise AssertionError(f"`tally worker --once` exited {r.returncode}:\n{r.stderr[-2000:]}")
        return json.loads(r.stdout.strip().splitlines()[-1])

    def sql(self, query: str, *params) -> list[dict]:
        with psycopg.connect(database_url(self.db_name), row_factory=dict_row, autocommit=True) as conn:
            cur = conn.execute(query, params)
            return cur.fetchall() if cur.description else []

    def redis(self) -> redis.Redis:
        return redis.Redis.from_url(REDIS_URL, decode_responses=True)


# --- tally's own test runner ---------------------------------------------------------------------

@dataclass
class SuiteRun:
    results: dict[str, bool]  # test id -> passed
    output: str
    returncode: int


def _node_names_files() -> bool:
    """Node 23 and newer put each test's file in its JUnit report; Node 22 doesn't."""
    try:
        out = subprocess.run([node(), "--version"], capture_output=True, text=True, timeout=20).stdout
        return int(out.strip().lstrip("v").split(".")[0]) >= 23
    except (OSError, ValueError, subprocess.TimeoutExpired):
        return False


def run_suite(build: Build, paths: list[str], timeout: int = 240) -> SuiteRun:
    """Run tests with the build's own runner (pytest, or node --test). Test ids look like
    `tests/learner/test_x.py::test_name` (py) or `tests/learner/x.test.ts::name` (ts)."""
    check_services()
    if build.variant == "ts" and not _node_names_files():
        # Node 22: run one file at a time, so every result can be named after its file.
        found = []
        for p in paths:
            for f in glob.glob(str(build.root / p)) or [str(build.root / p)]:
                found += glob.glob(f"{f}/**/*.test.ts", recursive=True) if Path(f).is_dir() else [f]
        files = sorted({str(Path(f).relative_to(build.root)) for f in found})
        if len(files) > 1:
            runs = [run_suite_once(build, [f], timeout, file=f) for f in files]
            merged: dict[str, bool] = {}
            for r in runs:
                merged.update(r.results)
            bad = [r.returncode for r in runs if r.returncode != 0]
            return SuiteRun(merged, "\n".join(r.output for r in runs), bad[0] if bad else 0)
        return run_suite_once(build, paths, timeout, file=files[0] if files else None)
    return run_suite_once(build, paths, timeout)


def run_suite_once(build: Build, paths: list[str], timeout: int, file: str | None = None) -> SuiteRun:
    report = build.root / f".junit-{secrets.token_hex(4)}.xml"
    if build.variant == "py":
        cmd = [tally_python(), "-m", "pytest", "-q", "-p", "no:cacheprovider", "-p", "no:randomly", f"--junitxml={report}", *paths]
    else:
        cmd = [node(), "--experimental-strip-types", "--no-warnings", "--test", "--test-concurrency=1",
               "--test-reporter=spec", "--test-reporter-destination=stdout",
               "--test-reporter=junit", f"--test-reporter-destination={report}", *paths]
    try:
        r = subprocess.run(cmd, cwd=build.root, env=build.env(), capture_output=True, text=True, timeout=timeout)
        out, code = r.stdout + r.stderr, r.returncode
    except subprocess.TimeoutExpired as e:
        out, code = f"(timed out after {timeout} s)\n{e.stdout or ''}", -1
    results = _parse_junit(report, build, file) if report.exists() else {}
    report.unlink(missing_ok=True)
    return SuiteRun(results, out if isinstance(out, str) else out.decode(errors="replace"), code)


def _parse_junit(path: Path, build: Build, only_file: str | None = None) -> dict[str, bool]:
    try:
        root = ET.parse(path).getroot()
    except ET.ParseError:
        return {}
    out = {}
    for case in root.iter("testcase"):
        failed = any(child.tag in ("failure", "error") for child in case)
        skipped = any(child.tag == "skipped" for child in case)
        name = case.get("name", "")
        if build.variant == "py":
            cls = case.get("classname", "")
            file = cls.replace(".", "/") + ".py"
            parts = cls.split(".")
            # pytest puts test classes in classname: tests.learner.test_x.TestThing
            if not (build.root / file).exists() and len(parts) > 1:
                file = "/".join(parts[:-1]) + ".py"
                name = f"{parts[-1]}::{name}"
            tid = f"{file}::{name}"
        else:
            file = case.get("file") or only_file or case.get("classname", "")
            try:
                file = str(Path(file).resolve().relative_to(build.root.resolve()))
            except ValueError:
                pass
            tid = f"{file}::{name}"
        if skipped:
            continue
        out[tid] = not failed
    return out
