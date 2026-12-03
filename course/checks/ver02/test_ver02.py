"""VER-02 · Write the test that breaks it.

What these checks verify:
  1. Your test file exists, has at least two tests, and each has a `would catch:` comment.
  2. Your tests pass against tally's own split_refund.
  3. Kill matrix: your tests run against five sealed implementations (V1 … V5). Some keep every
     promise in the docstring, some don't. Every one that breaks a promise must fail at least one
     of your tests, and no test may fail on one that keeps them all (that test is over-specified).
     The matrix is printed and written to VER-02/KILL-MATRIX.md.
  4. results.md explains each of V1 … V5, and has a reflection, in your words.

What they cannot judge (your reviewer will): whether your set is the smallest convincing one,
whether each `would catch:` line is true of its test, and whether your explanations are right.
"""

from __future__ import annotations

import tempfile
from pathlib import Path

import pytest

from harness import markdown as md
from harness.repo import REPO, words
from harness.sealed import unseal
from ver02 import runner

RESULTS = REPO / "VER-02" / "results.md"
# Which sealed implementations keep every promise in the docstring. Stored as a count only.
CORRECT_COUNT = 2


def _tests(variant):
    path = runner.FOLDER[variant] / runner.TESTS[variant]
    if not path.exists():
        pytest.fail(f"VER-02/{variant}/{runner.TESTS[variant]} doesn't exist yet.\nFix: python run.py start VER-02 --variant {variant} creates it.", pytrace=False)
    result = runner.run(variant)
    if not result.passed:
        pytest.fail(f"Your tests in VER-02/{variant}/{runner.TESTS[variant]} didn't run (or there are none). End of the output:\n{result.output[-2000:]}", pytrace=False)
    return result


def _matrix(variant):
    base = _tests(variant)
    with tempfile.TemporaryDirectory() as tmp:
        cols = {name: runner.run(variant, path).passed for name, path in runner.variants(variant, Path(tmp))}
    return base, cols


def test_tests_exist_and_say_what_they_catch(ver02_variant):
    result = _tests(ver02_variant)
    assert len(result.passed) >= 2, f"Found {len(result.passed)} test(s); expected at least two."
    comments = runner.would_catch(ver02_variant)
    missing = [name for name, ok in comments.items() if not ok]
    assert not missing, (
        "Each test needs a comment saying which wrong implementation it would catch, starting `would catch:`, just above or inside it.\n"
        "Missing for:\n  " + "\n  ".join(missing)
    )


def test_tests_pass_on_tally(ver02_variant):
    result = _tests(ver02_variant)
    failed = [t for t, ok in result.passed.items() if not ok]
    assert not failed, (
        "These tests fail against tally's own split_refund:\n  " + "\n  ".join(failed) + "\n"
        "Expected: they pass. If you think tally's implementation breaks the docstring, say so in results.md and your pull request.\n"
        + result.output[-2000:]
    )


def test_kill_matrix(ver02_variant):
    base, cols = _matrix(ver02_variant)
    if not all(base.passed.values()):
        pytest.fail("Your tests need to pass against tally's own split_refund first (see test_tests_pass_on_tally).", pytrace=False)
    tests = list(base.passed)
    header = "| test | " + " | ".join(cols) + " |\n|---|" + "---|" * len(cols) + "\n"
    rows = "".join(f"| {t} | " + " | ".join("pass" if cols[v].get(t, False) else "**FAIL**" for v in cols) + " |\n" for t in tests)
    table = header + rows
    (REPO / "VER-02" / "KILL-MATRIX.md").write_text("# VER-02 kill matrix\n\nWritten by `python run.py check VER-02`. FAIL means the test failed against that implementation.\n\n" + table)
    print("\n" + table)

    key = _key()
    wrong = [v for v in cols if not key[v]]
    right = [v for v in cols if key[v]]
    caught = [v for v in wrong if not all(cols[v].get(t, False) for t in tests)]
    over = [v for v in right if not all(cols[v].get(t, False) for t in tests)]
    assert not over and len(caught) == len(wrong), (
        f"Kill matrix (FAIL = your test failed against that implementation):\n\n{table}\n"
        f"{len(wrong)} of the five implementations break a promise in the docstring; your tests catch {len(caught)} of them.\n"
        f"{len(right)} keep every promise; your tests fail on {len(over)} of those, which means a test asserts something the\n"
        "docstring doesn't promise (it's over-specified).\n"
        "Work out from the matrix which is which, and say why in results.md. Then tighten or add tests."
    )


def _key() -> dict[str, bool]:
    # The answer key is sealed with the implementations: True for those that keep every promise.
    sealed = unseal(runner.SEALED)
    marks = {name: s.get("ok", None) for name, s in sealed.items()}
    if None in marks.values():
        raise RuntimeError("variants.sealed has no key; regenerate it")
    assert sum(marks.values()) == CORRECT_COUNT
    return marks


def test_results_explain_each_variant():
    if not RESULTS.exists():
        pytest.fail("VER-02/results.md doesn't exist yet.\nFix: python run.py start VER-02 --variant py (or ts) creates it.", pytrace=False)
    secs = md.sections(RESULTS.read_text(encoding="utf-8"))
    tmpl = md.sections((REPO / "VER-02" / "results-template.md").read_text(encoding="utf-8"))
    thin = []
    for name in ("V1", "V2", "V3", "V4", "V5", "Reflection"):
        s = next((x for x in secs if md.norm(x.title) == md.norm(name)), None)
        t = next((x for x in tmpl if md.norm(x.title) == md.norm(name)), None)
        if s is None or words(" ".join(md.own_words(s, t.text if t else ""))) < 15:
            thin.append(name)
    assert not thin, f"VER-02/results.md needs a few sentences of your own (15 words or more) under: {', '.join(thin)}."
