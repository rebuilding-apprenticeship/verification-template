# VER-01 checks

Run with `python run.py check VER-01` (needs Postgres and Redis: `python run.py doctor`).

| Check | What it verifies |
|---|---|
| `test_levels_table_complete` | `test-levels.md` has twelve rows, each with a level from the brief's list, a reason and what the wrong level would miss |
| `test_three_tests_and_reflection` | "My three tests" is filled in and the reflection is at most 200 words |
| `test_tests_name_three_claims` | your tests in `tally/<variant>/tests/learner/` cover at least three claims (not 5 or 12), each named after its claim |
| `test_tests_pass_on_tally` | they pass against tally as shipped, three runs in a row |
| `test_tests_catch_the_related_mutant` | for each claim you tested, a sealed broken build where that claim is false makes at least one of its tests fail (up to three runs, for concurrency tests) |

The broken builds are in `mutants.sealed`, compressed. The checks apply each to a temporary copy of tally; you never need to look at them, and the exercise is worth less if you do.

**Cannot judge:** whether your levels are sensible, whether your reasons hold, which claims need two levels, and whether a test really runs at the level you said. Your reviewer covers these.
