# VER-06 checks

Run with `python run.py check VER-06` (needs Postgres and Redis: `python run.py doctor`). About a minute: the mutation pass runs your suite thirteen times.

| Check | What it verifies |
|---|---|
| `test_code_is_as_shipped` | the tree under `VER-06/suite/<variant>/` is as shipped, apart from the suite file and `tests/learner/` |
| `test_suite_passes_and_nothing_is_skipped` | your suite passes on the code as it is, every test runs, none is skipped, and it still has 20 or more tests |
| `test_mutation_score` | twelve broken versions of the transfers code (sealed in `mutants.sealed`); your suite must fail on at least eleven. The suite as shipped fails on three |
| `test_lying_tests_md` | `lying-tests.md`: six or more complete rows, three or more unprotected behaviours, a reflection |

The broken versions are sealed, compressed so they don't show up in a search. Don't decode them: finding which behaviours the suite doesn't protect is the exercise.

**After you submit**, your reviewer's grader matches the lying tests you named with the planted ones and runs each of your fixed tests against the change it should catch.

**Cannot judge:** whether each demonstration really shows the test lying, whether your fixed tests are the cheapest convincing ones, and whether your unprotected behaviours are the ones that matter.
