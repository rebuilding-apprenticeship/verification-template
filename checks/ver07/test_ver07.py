"""VER-07 · The flaky test.

The four tests, in your tree VER-07/build/<variant>/ (you change both tests and code there):

  1 tests/test_statement_today.py   · tests/statementToday.test.ts    today's statement shows a new transfer
  2 tests/test_webhook_delivery.py  · tests/webhookDelivery.test.ts   worker delivers the pending webhook
  3 tests/test_worker.py            · tests/worker.test.ts            background worker delivers webhooks
  4 tests/test_balance_fresh.py     · tests/balanceFresh.test.ts      balance is fresh after a transfer with readers

What these checks verify:
  1. The retries are gone from the four tests, and the four tests still exist under their names.
  2. Each test passes, with retries off, under conditions a slow or distant CI runner produces:
     machines in far-apart time zones, many random test orders, a webhook receiver slow to answer,
     and ten repeated runs of all four.
  3. The defect in tally that one of the tests exposes is fixed in the code: a stress run against
     your tree's server (300 rounds of readers racing a transfer) never leaves a wrong balance.
     Weakening or deleting the test doesn't pass this; fixing the code does.
  4. flaky-report.md has, for each test, a hypothesis, a reproduction, a fix and evidence, plus which
     one is not a test problem; findings.yml has a finding record for that defect.

What they cannot judge: whether your hypotheses came before your fixes, whether your reproductions
really are deterministic, whether a fix addresses the root cause or a symptom the checks happen not
to provoke, and whether your account of why the race shows up "about one run in twenty" is right.
"""

from __future__ import annotations

import os
import re
import subprocess
import threading
import time

import httpx
import pytest

from harness import hunt, tally
from harness import markdown as md
from harness.repo import REPO, words

EX, SLOT = "VER-07", "build"
TESTS = {
    "py": [("tests/test_statement_today.py", "test_todays_statement_shows_a_new_transfer"),
           ("tests/test_webhook_delivery.py", "test_worker_delivers_the_pending_webhook"),
           ("tests/test_worker.py", "test_background_worker_delivers_webhooks"),
           ("tests/test_balance_fresh.py", "test_balance_is_fresh_after_a_transfer_with_readers")],
    "ts": [("tests/statementToday.test.ts", "today's statement shows a new transfer"),
           ("tests/webhookDelivery.test.ts", "worker delivers the pending webhook"),
           ("tests/worker.test.ts", "background worker delivers webhooks"),
           ("tests/balanceFresh.test.ts", "balance is fresh after a transfer with readers")],
}
DOC = REPO / EX / "flaky-report.md"


def _root(variant):
    return hunt.tree(EX, SLOT, variant)


def _run(variant, files, **env):
    root = _root(variant)
    build = tally.Build(variant, root)
    if variant == "py":
        cmd = [tally.tally_python(), "-m", "pytest", "-q", "-p", "no:cacheprovider", *files]
    else:
        cmd = [tally.node(), "--experimental-strip-types", "--no-warnings", "--test", "--test-concurrency=1", *files]
    r = subprocess.run(cmd, cwd=root, env={**build.env(), "TALLY_TEST_RETRIES": "1", **{k: str(v) for k, v in env.items()}},
                       capture_output=True, text=True, timeout=300)
    return r.returncode == 0, (r.stdout + r.stderr)[-2500:]


def test_retries_removed_and_tests_kept(ver07_variant):
    root = _root(ver07_variant)
    problems = []
    for file, name in TESTS[ver07_variant]:
        path = root / file
        if not path.exists():
            problems.append(f"{file} is gone. Keep the test (fix it, don't delete it).")
            continue
        text = path.read_text(encoding="utf-8")
        if name not in text:
            problems.append(f"{file}: the test '{name}' is gone. Keep its name, so the checks can find it.")
        if re.search(r"\bretry\(", text):
            problems.append(f"{file} still retries. A retried test hides the failure you need to see.")
    assert not problems, "\n".join(problems)


def test_four_tests_pass(ver07_variant):
    files = [f for f, _ in TESTS[ver07_variant]]
    ok, out = _run(ver07_variant, files)
    assert ok, f"The four tests should pass, with retries off (TALLY_TEST_RETRIES=1). They don't:\n{out}"


def test_statement_test_in_far_time_zones(ver07_variant):
    file = TESTS[ver07_variant][0][0]
    for zone in ("Pacific/Kiritimati", "Pacific/Pago_Pago"):
        ok, out = _run(ver07_variant, [file], TZ=zone)
        assert ok, f"{file} fails on a machine whose clock is set to {zone} (TZ={zone}).\nExpected: it passes anywhere.\n{out}"


def test_delivery_test_in_any_order(ver07_variant):
    file = TESTS[ver07_variant][1][0]
    for seed in range(1, 7):
        ok, out = _run(ver07_variant, [file], TALLY_TEST_SEED=seed)
        assert ok, f"{file} fails with the test order TALLY_TEST_SEED={seed}.\nExpected: it passes in every order.\n{out}"


def test_worker_test_with_a_slow_receiver(ver07_variant):
    file, name = TESTS[ver07_variant][2]
    args = [file, "-k", name] if ver07_variant == "py" else [f"--test-name-pattern={name}", file]
    ok, out = _run(ver07_variant, args, TALLY_TEST_RECEIVER_DELAY_MS=400)
    assert ok, f"{file} '{name}' fails when the webhook receiver takes 400 ms to answer (TALLY_TEST_RECEIVER_DELAY_MS=400).\n{out}"


def test_ten_runs_random_order(ver07_variant):
    files = [f for f, _ in TESTS[ver07_variant]]
    for i in range(10):
        ok, out = _run(ver07_variant, files, TALLY_TEST_SEED=100 + i)
        assert ok, f"Run {i + 1} of 10 of the four tests failed (TALLY_TEST_SEED={100 + i}):\n{out}"


def test_balance_race_fixed_in_the_code(ver07_variant, tmp_path):
    inst = tally.Instance(tally.Build(ver07_variant, _root(ver07_variant)), tmp_path / "race").start()
    try:
        a, b = inst.account("alice-token"), inst.account("bob-token")
        inst.fund(a, 10**9)
        r = inst.redis()
        url = f"http://127.0.0.1:{inst.port}"
        clients = [httpx.Client(base_url=url, timeout=30) for _ in range(17)]
        try:
            for i in range(300):
                r.delete(f"{inst.prefix}balance:{a}")
                barrier = threading.Barrier(17)

                def read(k):
                    barrier.wait()
                    time.sleep(k * 0.0005)
                    clients[k].get(f"/accounts/{a}/balance", headers={"Authorization": "Bearer alice-token"})

                def pay():
                    barrier.wait()
                    clients[16].post("/transfers", headers={"Authorization": "Bearer alice-token"}, json={"from_account": a, "to_account": b, "amount": 1})

                threads = [threading.Thread(target=read, args=(k,)) for k in range(16)] + [threading.Thread(target=pay)]
                for t in threads:
                    t.start()
                for t in threads:
                    t.join(30)
                truth = inst.sql("SELECT SUM(amount) AS s FROM ledger_entries WHERE account_id = %s", a)[0]["s"]
                got = inst.balance(a, "alice-token")
                assert got == truth, (
                    f"Round {i + 1} of 300: after sixteen balance reads raced one transfer, GET /balance says {got} but the ledger says {truth}.\n"
                    "A stale balance stayed in the cache. One of the four tests was right to fail: this is a defect in tally, not in the test.\n"
                    "Fix it in the code under VER-07/build/<variant>/ (not by changing the test)."
                )
        finally:
            for c in clients:
                c.close()
    finally:
        inst.stop()


def test_report_and_finding(ver07_variant):
    if not DOC.exists():
        pytest.fail("VER-07/flaky-report.md doesn't exist.\nFix: python run.py start VER-07 --variant py (or ts) creates it.", pytrace=False)
    secs = md.sections(DOC.read_text(encoding="utf-8"))
    tmpl = (REPO / EX / "flaky-report-template.md").read_text(encoding="utf-8")
    problems = []
    for n in range(1, 5):
        s = next((x for x in secs if re.match(rf"test\s*{n}\b", md.norm(x.title))), None)
        if s is None:
            problems.append(f"no '## Test {n} · …' section")
            continue
        text = "\n".join(md.own_words(s, tmpl)).lower()
        for field in ("hypothesis", "reproduction", "fix", "evidence"):
            m = re.search(rf"\*\*{field}:?\*\*:?(.*?)(?=\n- \*\*|\Z)", "\n".join(s.lines), flags=re.I | re.S)
            if not m or words(m.group(1)) < 6:
                problems.append(f"Test {n}: '{field.capitalize()}' is missing or too short")
    for title, n in (("not a test problem", 25), ("retries", 25)):
        s = md.find(secs, title)
        if s is None or words(" ".join(md.own_words(s, tmpl))) < n:
            problems.append(f"'{title}' section needs {n} words or more of your own")
    assert not problems, "VER-07/flaky-report.md isn't finished:\n  " + "\n  ".join(problems)
    hunt.findings(EX, SLOT, ver07_variant)
