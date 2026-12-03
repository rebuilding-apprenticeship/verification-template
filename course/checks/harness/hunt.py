"""Shared checks for the hunt-style exercises (VER-06 to VER-12): a materialised tree per pull
request, finding records, and exposing tests that must fail on the PR as shipped.

A *slot* is one pull request's folder: VER-08/pr-1, VER-09/pr, VER-07/build …
"""

from __future__ import annotations

import fnmatch
import hashlib
import json
from pathlib import Path

import pytest

from harness import tally
from harness.repo import REPO
from harness.findings import load

RUNS = 5


def trees(ex: str) -> dict:
    return json.loads((REPO / "course" / "checks" / ex.lower().replace("-", "") / "trees.json").read_text())


def slots(ex: str) -> list[str]:
    return sorted({k.split("/")[0] for k in trees(ex)})


def tree(ex: str, slot: str, variant: str) -> Path:
    root = REPO / ex / slot / variant
    if not root.is_dir():
        pytest.fail(f"{ex}/{slot}/{variant}/ doesn't exist.\nFix: python run.py start {ex} --variant {variant} creates it.", pytrace=False)
    return root


def digest(root: Path, owned: tuple[str, ...] = ()) -> dict[str, str]:
    out = {}
    for f in sorted(root.rglob("*")):
        rel = f.relative_to(root)
        if (f.is_file() and not f.is_symlink() and rel.parts[0] not in ("node_modules", ".venv")
                and "__pycache__" not in rel.parts and ".pytest_cache" not in rel.parts
                and rel.parts[:2] != ("tests", "learner") and not f.name.startswith(".junit-")
                and not any(fnmatch.fnmatch(str(rel), o) for o in owned)):
            out[str(rel)] = hashlib.sha256(f.read_bytes()).hexdigest()
    return out


def check_tree_as_shipped(ex: str, slot: str, variant: str, owned: tuple[str, ...] = ()) -> None:
    root = tree(ex, slot, variant)
    expected = {k: v for k, v in trees(ex)[f"{slot}/{variant}"].items() if not any(fnmatch.fnmatch(k, o) for o in owned)}
    actual = digest(root, owned)
    changed = sorted(f for f in expected if actual.get(f) != expected[f])
    extra = sorted(set(actual) - set(expected))
    mine = "tests/learner/" + (" and " + ", ".join(owned) if owned else "")
    assert not changed and not extra, (
        f"{ex}/{slot}/{variant}/ differs from what was shipped.\n"
        + (f"Changed or missing: {', '.join(changed)}\n" if changed else "")
        + (f"Added: {', '.join(extra)}\n" if extra else "")
        + f"Only {mine} is yours: put the rest back (git checkout -- <file>, or delete the folder and run python run.py start again).\n"
        "Your tests run against the reviewer's own builds, so changes to the code wouldn't travel anyway."
    )


def findings(ex: str, slot: str, variant: str, at_least: int = 1):
    root = tree(ex, slot, variant)
    path = REPO / ex / slot / "findings.yml"
    if not path.exists():
        pytest.fail(f"{ex}/{slot}/findings.yml doesn't exist.\nFix: python run.py start {ex} --variant {variant} creates it from the template.", pytrace=False)
    found, problems = load(path)
    assert not problems, f"{ex}/{slot}/findings.yml:\n  " + "\n  ".join(problems)
    assert len(found) >= at_least, (
        f"{ex}/{slot}/findings.yml has {len(found)} finding(s). This PR has at least {at_least} defect(s) worth reporting.\n"
        "Unsure findings are welcome: mark the confidence honestly."
    )
    bad = []
    for i, f in enumerate(found, 1):
        p = root / f.file
        if not p.is_file():
            bad.append(f"finding {i}: location.file {f.file} isn't a file in {ex}/{slot}/{variant}/")
            continue
        n = len(p.read_text(encoding="utf-8", errors="replace").splitlines())
        if f.lines[1] > n:
            bad.append(f"finding {i}: lines {list(f.lines)} go past the end of {f.file} ({n} lines)")
        if f.exposing_test and not f.exposing_test.startswith("tests/learner/"):
            bad.append(f"finding {i}: exposing_test {f.exposing_test} should be under tests/learner/")
    assert not bad, f"{ex}/{slot}/findings.yml:\n  " + "\n  ".join(bad)
    return found


def check_exposing_tests(ex: str, slot: str, variant: str, need_one: bool = False, runs: int = RUNS, env: dict | None = None) -> None:
    root = tree(ex, slot, variant)
    found = findings(ex, slot, variant)
    tests = sorted({f.exposing_test for f in found if f.exposing_test})
    if not tests:
        if need_one:
            pytest.fail(f"{ex}/{slot}: at least one finding needs an exposing test (the others may be `none`, with an argument).", pytrace=False)
        pytest.skip(f"{ex}/{slot}: no finding has an exposing test; they all go to your reviewer as written arguments.")
    build = tally.Build(variant, root)
    files = sorted({t.split("::")[0] for t in tests})
    missing = [f for f in files if not (root / f).is_file()]
    assert not missing, f"{ex}/{slot}: these test files don't exist in {ex}/{slot}/{variant}/: {missing}"
    fails = {t: 0 for t in tests}
    last = None
    for _ in range(runs):
        last = tally.run_suite(build, files)
        for t in tests:
            if last.results.get(t) is False:
                fails[t] += 1
    never = [t for t in tests if t not in last.results]
    assert not never, (
        f"{ex}/{slot}: these exposing tests weren't found when their files ran:\n  " + "\n  ".join(never) + "\n"
        f"Tests that did run: {sorted(last.results) or 'none'}\nExpected the id as <file>::<test name>.\n" + last.output[-1500:]
    )
    passes = [t for t, n in fails.items() if n == 0]
    flaky = [f"{t} (failed {n} of {runs})" for t, n in fails.items() if 0 < n < runs]
    assert not passes and not flaky, (
        f"{ex}/{slot}: an exposing test should fail on the PR as shipped, every time ({runs} runs).\n"
        + ("These pass, so they don't expose anything in this build:\n  " + "\n  ".join(passes) + "\n" if passes else "")
        + ("These are flaky (a flaky test can't confirm a finding; for a race, make the overlap certain):\n  " + "\n  ".join(flaky) + "\n" if flaky else "")
        + f"Read each test's failure message: python run.py run {ex}" + (f" PR={slot.split('-')[1]}" if "-" in slot else "") + "."
    )


VERDICTS = ("ship with conditions", "don't ship", "do not ship", "dont ship", "ship")


def verdict_of(text: str) -> str | None:
    t = text.lower().replace("’", "'")
    return next((v for v in VERDICTS if v in t), None)


def check_plan(ex: str, slot: str, min_claims: int = 3, verdict_words: int = 30, template: str = "plan-template.md") -> None:
    """plan.md: a claims table with at least `min_claims` filled rows, and a verdict with a justification."""
    from harness import markdown as md
    from harness.repo import words

    path = REPO / ex / slot / "plan.md"
    if not path.exists():
        pytest.fail(f"{ex}/{slot}/plan.md doesn't exist.\nFix: python run.py start {ex} --variant py (or ts) creates it.", pytrace=False)
    secs = md.sections(path.read_text(encoding="utf-8"))
    tmpl = (REPO / ex / template).read_text(encoding="utf-8") if (REPO / ex / template).exists() else ""
    problems = []
    claims = md.find(secs, "claims")
    rows = [r for r in md.table(claims)] if claims else []
    filled = [r for r in rows if md.filled(r.get("claim", "")) and md.filled(r.get(next((k for k in r if k.startswith("how")), ""), ""))]
    if len(filled) < min_claims:
        problems.append(f"Claims: {len(filled)} filled row(s) (claim and how you'll check it); expected at least {min_claims}")
    v = md.find(secs, "verdict")
    own = " ".join(md.own_words(v, tmpl)) if v else ""
    if not v or verdict_of(own) is None:
        problems.append("Verdict: say ship, don't ship, or ship with conditions (after **Verdict:**)")
    elif words(own) < verdict_words:
        problems.append(f"Verdict: needs a justification of {verdict_words} words or more (why, conditions, remaining risk)")
    assert not problems, f"{ex}/{slot}/plan.md isn't finished:\n  " + "\n  ".join(problems)
