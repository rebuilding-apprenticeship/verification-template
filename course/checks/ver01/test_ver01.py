"""VER-01 · Where should this be tested?

What these checks verify:
  1. test-levels.md has a row for each of the twelve claims, each with a level the brief names,
     a reason and what the wrong level would miss, in your words.
  2. "My three tests" and a reflection of at most 200 words are there.
  3. Your tests in tally/<variant>/tests/learner/ cover at least three different claims, and each
     says which claim it is for.
  4. They pass against tally as shipped, three runs in a row.
  5. Each one fails against a deliberately broken build of tally related to its claim (sealed in
     mutants.sealed): a test that still passes when the behaviour it claims to check is broken
     proves nothing.

What they cannot judge (your reviewer will): whether the levels you chose are sensible, whether
your reasons hold up, and whether your tests are at the level you said.
"""

from __future__ import annotations

import re
import tempfile
from pathlib import Path

import pytest

from harness import markdown as md
from harness import tally
from harness.repo import REPO, words
from harness.sealed import apply_edits, unseal

DOC = REPO / "VER-01" / "test-levels.md"
TEMPLATE = (REPO / "VER-01" / "test-levels-template.md").read_text(encoding="utf-8")
LEVELS = ("unit", "collaborator", "integration", "concurrency", "harness", "end-to-end", "end to end", "e2e",
          "load", "observe", "production", "monitor", "stress", "contract", "property")
UNTESTABLE = {5: "a load test", 12: "observing production"}
RUNS = 3


def _doc():
    if not DOC.exists():
        pytest.fail("VER-01/test-levels.md doesn't exist yet.\nFix: python run.py start VER-01 --variant py (or ts) creates it.", pytrace=False)
    return md.sections(DOC.read_text(encoding="utf-8"))


def _learner_tests(variant: str) -> tuple[tally.Build, dict[int, list[str]], tally.SuiteRun]:
    build = tally.shipped(variant)
    folder = build.root / "tests" / "learner"
    pattern = "test_*.py" if variant == "py" else "*.test.ts"
    files = sorted(str(p.relative_to(build.root)) for p in folder.glob(pattern)) if folder.exists() else []
    if not files:
        pytest.fail(
            f"No tests found in tally/{variant}/tests/learner/ (looked for {pattern}).\n"
            "Expected: your three tests there, one or more files. See course/briefs/VER-01.md.",
            pytrace=False,
        )
    run = tally.run_suite(build, files)
    if not run.results:
        pytest.fail(f"Your tests in tally/{variant}/tests/learner/ didn't run. End of the output:\n{run.output[-2500:]}", pytrace=False)
    by_claim: dict[int, list[str]] = {}
    for tid in run.results:
        m = re.search(r"claim[\s_-]*(\d+)", tid.split("::", 1)[1], re.I)
        if m:
            by_claim.setdefault(int(m.group(1)), []).append(tid)
    return build, by_claim, run


def test_levels_table_complete():
    levels = md.find(_doc(), "levels")
    rows = md.table(levels) if levels else []
    by_number = {}
    for r in rows:
        n = re.sub(r"\D", "", r.get("", "") or next(iter(r.values()), ""))
        if n:
            by_number[int(n)] = list(r.values())
    missing = [n for n in range(1, 13) if n not in by_number]
    if missing:
        pytest.fail(f"The Levels table in VER-01/test-levels.md has no row for claim(s) {missing}. Expected 12 rows, numbered 1 to 12.", pytrace=False)
    problems = []
    for n in range(1, 13):
        cells = by_number[n]
        level, reason, miss = (cells + ["", "", ""])[2:5]
        if not md.filled(level) or not any(k in level.lower() for k in LEVELS):
            problems.append(f"claim {n}: the Level cell ({level or 'empty'!r}) doesn't name one of the levels in VER-01/claims.md")
        if words(reason) < 6:
            problems.append(f"claim {n}: the reason is missing or shorter than a sentence")
        if words(miss) < 6:
            problems.append(f"claim {n}: 'what the wrong level would miss' is missing or shorter than a sentence")
    if problems:
        pytest.fail("VER-01/test-levels.md isn't finished:\n  " + "\n  ".join(problems), pytrace=False)


def test_three_tests_and_reflection():
    secs = _doc()
    tmpl = md.sections(TEMPLATE)
    three = md.find(secs, "three tests")
    if not (three and md.own_words(three, md.find(tmpl, "three tests").text)):
        pytest.fail("VER-01/test-levels.md: 'My three tests' is empty. Say which claims you implemented, where, and at what level.", pytrace=False)
    refl = md.find(secs, "reflection")
    n = words(" ".join(md.own_words(refl, md.find(tmpl, "reflection").text))) if refl else 0
    if n == 0:
        pytest.fail("VER-01/test-levels.md: the Reflection is empty.", pytrace=False)
    if n > 200:
        pytest.fail(f"The Reflection is {n} words; the brief asks for at most 200.", pytrace=False)


def test_tests_name_three_claims(ver01_variant):
    _, by_claim, run = _learner_tests(ver01_variant)
    untestable = sorted(set(by_claim) & set(UNTESTABLE))
    assert not untestable, (
        f"You have tests labelled for claim(s) {untestable}. Those claims need {', '.join(UNTESTABLE[c] for c in untestable)}, "
        "which a test in this repository can't do. Describe how you'd check them in test-levels.md and pick other claims to implement."
    )
    unlabelled = [t for t in run.results if not re.search(r"claim[\s_-]*\d+", t.split("::", 1)[1], re.I)]
    claims = sorted(c for c in by_claim if 1 <= c <= 12)
    assert len(claims) >= 3, (
        f"Your tests cover {len(claims)} claim(s): {claims or 'none'}. Expected tests for at least three different claims.\n"
        + ("Python: put the claim number in the test's name, e.g. test_claim2_concurrent_transfers_cannot_overdraw.\n"
           if ver01_variant == "py" else 'TypeScript: put it in the test name, e.g. test("claim 2: concurrent transfers can\'t overdraw", …).\n')
        + (f"Tests without a claim number: {unlabelled}" if unlabelled else "")
    )


def test_tests_pass_on_tally(ver01_variant):
    build, by_claim, first = _learner_tests(ver01_variant)
    files = sorted({t.split("::")[0] for t in first.results})
    for i in range(RUNS):
        run = first if i == 0 else tally.run_suite(build, files)
        failed = [t for t, ok in run.results.items() if not ok]
        assert not failed, (
            f"Run {i + 1} of {RUNS}: these tests fail against tally as shipped:\n  " + "\n  ".join(failed) + "\n"
            "Expected: they pass. The claims hold for tally 1.0 (as far as anyone knows), so a failing test is wrong,\n"
            "flaky, or has found a real defect. If you think it's a real defect, say so in your pull request.\n\n"
            + run.output[-2500:]
        )


def test_tests_catch_the_related_mutant(ver01_variant):
    build, by_claim, base = _learner_tests(ver01_variant)
    if not base.results or not all(base.results.values()):
        pytest.fail("Your tests need to pass on tally first (see test_tests_pass_on_tally).", pytrace=False)
    mutants = {m["claim"]: (mid, m) for mid, m in unseal(Path(__file__).parent / "mutants.sealed").items()}
    report, survivors = [], []
    for claim in sorted(c for c in by_claim if c in mutants):
        mid, m = mutants[claim]
        tests = by_claim[claim]
        with tempfile.TemporaryDirectory() as tmp:
            broken = tally.copy_build(build, Path(tmp) / "broken")
            apply_edits(broken.root, m["edits"][ver01_variant])
            killed = set()
            for _ in range(RUNS):
                run = tally.run_suite(broken, sorted({t.split("::")[0] for t in tests}))
                killed |= {t for t in tests if not run.results.get(t, False)}
                if killed:
                    break
        report.append(f"claim {claim}: {'caught by ' + ', '.join(sorted(killed)) if killed else 'NOT caught'}")
        if not killed:
            survivors.append(claim)
    assert not survivors, (
        "For each claim you tested, the checks broke tally so that the claim is false, and ran your tests for that claim.\n"
        "These claims' tests still passed on the broken build, so they can't tell whether the claim holds:\n  "
        + "\n  ".join(report) + "\n\n"
        "Look at what the test asserts and at the level it runs. A test that can't fail when the behaviour breaks proves nothing.\n"
        "If you're sure your test is right and the broken build doesn't touch what it checks, say so in your pull request."
    )
