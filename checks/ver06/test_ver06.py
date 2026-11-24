"""VER-06 · Tests that lie.

Your tree is VER-06/suite/<variant>/; the suite is tests/test_transfers_suite.py (Python) or
tests/transfers.test.ts (TypeScript), and it is yours to change. The rest of the tree is not.

What these checks verify:
  1. The rest of the tree is as shipped (the code under test is tally's own).
  2. Your suite passes on the code as it is, every test runs, and nothing is skipped.
  3. Mutation pass: the checks break the transfers code in twelve different ways (sealed in
     mutants.sealed) and run your suite against each. The suite as shipped notices three. Yours has
     to notice at least eleven. The score is printed; which ones survive is not (finding them is the
     exercise).
  4. lying-tests.md lists the lying tests you found (at least six rows), the unprotected behaviours,
     and a reflection.

After you submit, the reviewer's grader checks each lying test you named against the planted ones,
and checks that your fixed version of each fails on the change it should catch.

What they cannot judge: whether each "how I showed it lies" really shows it, whether your fixed
tests are the cheapest convincing ones, and whether your list of unprotected behaviours is the
one that matters.
"""

from __future__ import annotations

import secrets
import subprocess
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

from harness import hunt, tally
from harness import markdown as md
from harness.repo import REPO, words
from harness.sealed import apply_edits, unseal

EX, SLOT = "VER-06", "suite"
SUITE = {"py": "tests/test_transfers_suite.py", "ts": "tests/transfers.test.ts"}
SEALED = Path(__file__).parent / "mutants.sealed"
SHIPPED_KILLS, NEEDED = 3, 11
DOC = REPO / EX / "lying-tests.md"


def _run(build: tally.Build) -> tuple[dict[str, str], str]:
    """{test: passed|failed|skipped} for the suite file, and the output."""
    report = build.root / f".junit-{secrets.token_hex(4)}.xml"
    if build.variant == "py":
        cmd = [tally.tally_python(), "-m", "pytest", "-p", "no:cacheprovider", f"--junitxml={report}", SUITE["py"]]
    else:
        cmd = [tally.node(), "--experimental-strip-types", "--no-warnings", "--test", "--test-reporter=spec",
               "--test-reporter-destination=stdout", "--test-reporter=junit", f"--test-reporter-destination={report}", SUITE["ts"]]
    try:
        r = subprocess.run(cmd, cwd=build.root, env=build.env(), capture_output=True, text=True, timeout=240)
        out = r.stdout + r.stderr
        failed_run = r.returncode != 0
    except subprocess.TimeoutExpired:
        out, failed_run = "(timed out)", True
    results = {}
    if report.exists():
        try:
            for c in ET.parse(report).getroot().iter("testcase"):
                tags = {x.tag for x in c}
                results[c.get("name", "")] = "failed" if tags & {"failure", "error"} else ("skipped" if "skipped" in tags else "passed")
        except ET.ParseError:
            pass
        report.unlink()
    if failed_run and "failed" not in results.values():
        results["(the run itself)"] = "failed"
    return results, out


def _build(variant):
    root = hunt.tree(EX, SLOT, variant)
    if not (root / SUITE[variant]).exists():
        pytest.fail(f"{EX}/{SLOT}/{variant}/{SUITE[variant]} is gone. Fix the lying tests; don't delete the suite.", pytrace=False)
    return tally.Build(variant, root)


def test_code_is_as_shipped(ver06_variant):
    hunt.check_tree_as_shipped(EX, SLOT, ver06_variant, owned=(SUITE[ver06_variant],))


def test_suite_passes_and_nothing_is_skipped(ver06_variant):
    results, out = _run(_build(ver06_variant))
    failed = [t for t, s in results.items() if s == "failed"]
    skipped = [t for t, s in results.items() if s == "skipped"]
    assert results and not failed, f"Your suite should pass on the code as it is. These fail:\n  " + "\n  ".join(failed or ["(no tests ran)"]) + "\n" + out[-2000:]
    assert not skipped, ("These tests were skipped. A skipped test protects nothing: make it run, or say in lying-tests.md why it shouldn't.\n  "
                         + "\n  ".join(skipped))
    assert len(results) >= 20, f"The suite has {len(results)} tests; it shipped with more than 20. Fix lying tests rather than deleting them."


def test_mutation_score(ver06_variant):
    build = _build(ver06_variant)
    base, out = _run(build)
    if not base or "failed" in base.values():
        pytest.fail("Your suite needs to pass on the code as it is first (see test_suite_passes_and_nothing_is_skipped).", pytrace=False)
    killed, survived = [], []
    with tempfile.TemporaryDirectory() as tmp:
        for name, m in sorted(unseal(SEALED).items()):
            mutated = tally.copy_build(build, Path(tmp) / name)
            apply_edits(mutated.root, m["edits"][ver06_variant])
            results, _ = _run(mutated)
            (killed if "failed" in results.values() else survived).append(name)
    print(f"\nmutation score: your suite notices {len(killed)} of {len(killed) + len(survived)} broken builds (the suite as shipped noticed {SHIPPED_KILLS})")
    assert len(killed) >= NEEDED, (
        f"Mutation score: your suite notices {len(killed)} of {len(killed) + len(survived)} broken versions of the transfers code.\n"
        f"The suite as shipped noticed {SHIPPED_KILLS}. Expected at least {NEEDED}.\n"
        f"Surviving: {', '.join(survived)} (which behaviour each breaks is for you to find: which tests claim to protect something they don't?)"
    )


def test_lying_tests_md():
    if not DOC.exists():
        pytest.fail("VER-06/lying-tests.md doesn't exist.\nFix: python run.py start VER-06 --variant py (or ts) creates it.", pytrace=False)
    secs = md.sections(DOC.read_text(encoding="utf-8"))
    tmpl = (REPO / EX / "lying-tests-template.md").read_text(encoding="utf-8")
    problems = []
    s = md.find(secs, "lying tests")
    rows = [r for r in md.table(s)] if s else []
    full = [r for r in rows if all(md.filled(v) for v in r.values()) and len(r) >= 4]
    if len(full) < 6:
        problems.append(f"Lying tests: {len(full)} complete row(s); expected at least six (test, why it lies, how you showed it, fixed test)")
    u = md.find(secs, "unprotected")
    if u is None or len(md.list_items(u)) < 3:
        problems.append("Unprotected behaviours: list at least three")
    r = md.find(secs, "reflection")
    if r is None or words(" ".join(md.own_words(r, tmpl))) < 40:
        problems.append("Reflection: needs a paragraph of your own (40 words or more)")
    assert not problems, "VER-06/lying-tests.md isn't finished:\n  " + "\n  ".join(problems)
