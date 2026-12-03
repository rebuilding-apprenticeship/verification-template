"""VER-03 · Defect hunt I: D1–D2.

What these checks verify (in your repository; the clean builds aren't here):
  1. Each PR's tree (VER-03/pr-N/<variant>/) exists and its code is exactly as shipped. Only
     tests/learner/ is yours. The grader runs your tests against its own builds, so changes to the
     code wouldn't travel anyway.
  2. Each PR's findings.yml is well formed and has at least one finding; locations point at real
     lines in real files of that tree.
  3. Each exposing test exists and fails on the PR as shipped, five runs out of five. A test that
     passes on the shipped PR exposes nothing; one that fails sometimes is flaky.
  4. HUNT-NOTES.md has a paragraph for each PR.

What happens after you submit (reviewer-run grader, not here): each exposing test is run five times
against the clean build and against single-defect builds. A finding is confirmed if its test fails
on the defective build and passes on the clean one every time. The grader also matches locations
and classes, and lists findings that match no planted defect for your reviewer to discuss.

What nothing automated can judge: whether your explanations show understanding, findings without
a test, and whether a "false alarm" is in fact a reasonable concern.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest

from harness import markdown as md
from harness import tally
from harness.repo import REPO, words
from harness.findings import load

PRS = (1, 2, 3)
RUNS = 5
TREES = json.loads((Path(__file__).parent / "trees.json").read_text())


def _tree(pr: int, variant: str) -> Path:
    root = REPO / "VER-03" / f"pr-{pr}" / variant
    if not root.is_dir():
        pytest.fail(f"VER-03/pr-{pr}/{variant}/ doesn't exist.\nFix: python run.py start VER-03 --variant {variant} creates the three PR trees.", pytrace=False)
    return root


def _digest(root: Path) -> dict[str, str]:
    out = {}
    for f in sorted(root.rglob("*")):
        rel = f.relative_to(root)
        if (f.is_file() and not f.is_symlink() and rel.parts[0] not in ("node_modules", ".venv")
                and "__pycache__" not in rel.parts and ".pytest_cache" not in rel.parts
                and rel.parts[:2] != ("tests", "learner") and not f.name.startswith(".junit-")):
            out[str(rel)] = hashlib.sha256(f.read_bytes()).hexdigest()
    return out


def _findings(pr: int):
    path = REPO / "VER-03" / f"pr-{pr}" / "findings.yml"
    if not path.exists():
        pytest.fail(f"VER-03/pr-{pr}/findings.yml doesn't exist.\nFix: python run.py start VER-03 --variant py (or ts) creates it from the template.", pytrace=False)
    return load(path)


@pytest.mark.parametrize("pr", PRS)
def test_tree_is_as_shipped(ver03_variant, pr):
    root = _tree(pr, ver03_variant)
    expected, actual = TREES[f"pr-{pr}/{ver03_variant}"], _digest(root)
    changed = sorted(f for f in expected if actual.get(f) != expected[f])
    extra = sorted(set(actual) - set(expected))
    assert not changed and not extra, (
        f"VER-03/pr-{pr}/{ver03_variant}/ differs from the pull request as shipped.\n"
        + (f"Changed or missing: {', '.join(changed)}\n" if changed else "")
        + (f"Added outside tests/learner/: {', '.join(extra)}\n" if extra else "")
        + "Only tests/learner/ is yours: put the code back (git checkout -- <file>, or delete the folder and run python run.py start again).\n"
        "Your tests run against the reviewer's own builds, so changes to the code wouldn't travel anyway."
    )


@pytest.mark.parametrize("pr", PRS)
def test_findings_well_formed(ver03_variant, pr):
    root = _tree(pr, ver03_variant)
    found, problems = _findings(pr)
    assert not problems, f"VER-03/pr-{pr}/findings.yml:\n  " + "\n  ".join(problems)
    assert found, (
        f"VER-03/pr-{pr}/findings.yml has no findings yet. Every PR in this hunt has at least one planted defect.\n"
        "Unsure findings are welcome: mark the confidence honestly."
    )
    bad = []
    for i, f in enumerate(found, 1):
        path = root / f.file
        if not path.is_file():
            bad.append(f"finding {i}: location.file {f.file} isn't a file in VER-03/pr-{pr}/{ver03_variant}/")
            continue
        n = len(path.read_text(encoding="utf-8", errors="replace").splitlines())
        if f.lines[1] > n:
            bad.append(f"finding {i}: lines {list(f.lines)} go past the end of {f.file} ({n} lines)")
        if f.exposing_test and not f.exposing_test.startswith("tests/learner/"):
            bad.append(f"finding {i}: exposing_test {f.exposing_test} should be under tests/learner/ (the rest of the tree is the PR's)")
    assert not bad, f"VER-03/pr-{pr}/findings.yml:\n  " + "\n  ".join(bad)


@pytest.mark.parametrize("pr", PRS)
def test_exposing_tests_fail_on_the_pr(ver03_variant, pr):
    root = _tree(pr, ver03_variant)
    found, problems = _findings(pr)
    if problems or not found:
        pytest.fail(f"Fix VER-03/pr-{pr}/findings.yml first (see test_findings_well_formed).", pytrace=False)
    tests = sorted({f.exposing_test for f in found if f.exposing_test})
    if not tests:
        pytest.skip(f"PR {pr}: no finding has an exposing test; they all go to your reviewer as written arguments.")
    build = tally.Build(ver03_variant, root)
    files = sorted({t.split("::")[0] for t in tests})
    missing_files = [f for f in files if not (root / f).is_file()]
    assert not missing_files, f"PR {pr}: these test files don't exist in VER-03/pr-{pr}/{ver03_variant}/: {missing_files}"
    fails = {t: 0 for t in tests}
    last = None
    for _ in range(RUNS):
        last = tally.run_suite(build, files)
        for t in tests:
            if last.results.get(t) is False:
                fails[t] += 1
    never_ran = [t for t in tests if t not in last.results]
    assert not never_ran, (
        f"PR {pr}: these exposing tests weren't found when their files ran:\n  " + "\n  ".join(never_ran) + "\n"
        f"Tests that did run: {sorted(last.results) or 'none'}\n"
        "Expected the id as <file>::<test name>, exactly as the test is named.\n" + last.output[-1500:]
    )
    passes = [t for t, n in fails.items() if n == 0]
    flaky = [f"{t} (failed {n} of {RUNS})" for t, n in fails.items() if 0 < n < RUNS]
    assert not passes and not flaky, (
        f"PR {pr}: an exposing test should fail on the PR as shipped, every time.\n"
        + (f"These pass, so they don't expose anything in this build:\n  " + "\n  ".join(passes) + "\n" if passes else "")
        + (f"These are flaky (a flaky test can't confirm a finding):\n  " + "\n  ".join(flaky) + "\n" if flaky else "")
        + "Check that the test fails for the reason you think: read its failure message (python run.py run VER-03 --pr  + str(pr) + )."
    )


def test_hunt_notes():
    path = REPO / "VER-03" / "HUNT-NOTES.md"
    if not path.exists():
        pytest.fail("VER-03/HUNT-NOTES.md doesn't exist.\nFix: python run.py start VER-03 --variant py (or ts) creates it.", pytrace=False)
    secs = md.sections(path.read_text(encoding="utf-8"))
    thin = []
    for pr in PRS:
        s = next((x for x in secs if md.norm(x.title) == f"pr {pr}"), None)
        if s is None or words(" ".join(md.own_words(s))) < 40:
            thin.append(f"PR {pr}")
    assert not thin, f"VER-03/HUNT-NOTES.md needs a paragraph (40 words or more) for: {', '.join(thin)}."
