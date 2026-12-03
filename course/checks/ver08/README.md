# VER-08 checks

Run with `python run.py check VER-08` (needs Postgres and Redis: `python run.py doctor`).

| Check | What it verifies |
|---|---|
| `test_tree_is_as_shipped[pr]` | `VER-08/pr-N/<variant>/` matches the PR as shipped (digests in `trees.json`), apart from `tests/learner/` |
| `test_plan_and_verdict[pr]` | `plan.md`: at least three claims, each with how you'll check it, and a verdict (ship / don't ship / ship with conditions) with a justification |
| `test_findings_well_formed[pr]` | `findings.yml` parses, has at least one finding, every location is a real file and line range |
| `test_exposing_tests_fail_on_the_pr[pr]` | at least one exposing test per PR, and each fails on the PR as shipped in five runs out of five |

**Run by your reviewer after you submit:** each exposing test five times against the clean build, the shipped PR and each single-defect build; attribution; location and class matching; a score card.

**Cannot judge:** whether your plan drove the hunt, whether your explanations name the interleaving or condition, and whether your verdict states the remaining risk.
