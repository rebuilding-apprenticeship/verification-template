# VER-07 checks

Run with `python run.py check VER-07` (needs Postgres and Redis: `python run.py doctor`). About two minutes. Every run is with retries off (`TALLY_TEST_RETRIES=1`).

| Check | What it verifies |
|---|---|
| `test_retries_removed_and_tests_kept` | the four tests still exist under their names, and none of them retries |
| `test_four_tests_pass` | the four tests pass |
| `test_statement_test_in_far_time_zones` | test 1 passes with the machine's clock in a time zone far east and far west of UTC |
| `test_delivery_test_in_any_order` | test 2 passes with six different test orders (`TALLY_TEST_SEED`) |
| `test_worker_test_with_a_slow_receiver` | test 3 passes when the webhook receiver takes 400 ms to answer |
| `test_ten_runs_random_order` | all four pass ten runs in a row, each in a different order |
| `test_balance_race_fixed_in_the_code` | a stress run against your tree's server (300 rounds of sixteen reads racing a transfer) never leaves a wrong balance in the cache |
| `test_report_and_finding` | `flaky-report.md`: hypothesis, reproduction, fix and evidence for each test; which one isn't a test problem; why retries hurt. `build/findings.yml` has a finding |

**After you submit**, your reviewer's grader runs your finding's exposing test against the build as shipped and against a fixed build.

**Cannot judge:** whether your hypotheses came first, whether your reproductions are deterministic, whether a fix is at the root cause, and your explanation of the failure rate.
