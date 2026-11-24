# VER-03 checks

Run with `python run.py check VER-03` (needs Postgres and Redis: `python run.py doctor`). These are the learner-side half of the matching rules; the other half needs the clean builds, which aren't in this repository.

| Check | What it verifies |
|---|---|
| `test_tree_is_as_shipped[pr]` | `VER-03/pr-N/<variant>/` matches the PR as shipped (digests in `trees.json`), apart from `tests/learner/` |
| `test_findings_well_formed[pr]` | `findings.yml` parses, has at least one finding, every field is valid, and each location is a real file and line range in that tree |
| `test_exposing_tests_fail_on_the_pr[pr]` | each exposing test fails on the PR as shipped in five runs out of five (passes: exposes nothing; mixed: flaky) |
| `test_hunt_notes` | `HUNT-NOTES.md` has a paragraph per PR |

**Run by your reviewer after you submit** (`_reference/verification/grader/grade.py` in the reviewers' repository): each exposing test five times against the clean build, the shipped PR and each single-defect build; confirmed / fails on clean too / exposes nothing / flaky; attribution to planted defects; location and class matching; a score card with true positives, weighted recall, false-alarm candidates and provisional precision.

**Cannot judge:** explanation quality, findings without a test, and whether a false alarm is a reasonable concern. Your reviewer covers these.
