"""VER-08 · Defect hunt II: D3 and concurrency.

What these checks verify (in your repository; the clean builds aren't here):
  1. Each PR's tree (VER-08/pr-N/<variant>/) is exactly as shipped. Only tests/learner/ is yours.
  2. Each PR's plan.md has a verification plan (at least three claims, each with how you'll check
     it) and a verdict with a justification.
  3. Each PR's findings.yml is well formed, with at least one finding, at real lines.
  4. Each PR has at least one exposing test, and every exposing test fails on the PR as shipped,
     five runs out of five. For a race, that means the overlap has to be certain, not lucky.

After you submit, the reviewer's grader runs each exposing test against the clean build and
single-defect builds (five times each) and attributes it (curriculum §6).

What nothing automated can judge: whether your plan drove the hunt, whether your explanation
names the interleaving or condition that causes the failure, and whether your verdict states the
remaining risk. Your reviewer covers these.
"""

import pytest

from harness import hunt

EX = "VER-08"
SLOTS = ("pr-1", "pr-2", "pr-3")


@pytest.mark.parametrize("slot", SLOTS)
def test_tree_is_as_shipped(ver08_variant, slot):
    hunt.check_tree_as_shipped(EX, slot, ver08_variant)


@pytest.mark.parametrize("slot", SLOTS)
def test_plan_and_verdict(ver08_variant, slot):
    hunt.check_plan(EX, slot)


@pytest.mark.parametrize("slot", SLOTS)
def test_findings_well_formed(ver08_variant, slot):
    hunt.findings(EX, slot, ver08_variant)


@pytest.mark.parametrize("slot", SLOTS)
def test_exposing_tests_fail_on_the_pr(ver08_variant, slot):
    hunt.check_exposing_tests(EX, slot, ver08_variant, need_one=True)
