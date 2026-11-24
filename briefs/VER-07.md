# VER-07 · The flaky test

**AI policy: OFF** · ~5 hours · Competencies: C3 verification, C1 mental models

## Why no tools here

Flaky tests teach teams to ignore red builds, and that is how real defects get through. Diagnosing flakiness needs a mental model of what in the test is not controlled: time, ordering, shared state, the network, the scheduler. Sometimes the "flaky test" is a real race in the code. You need to form and test the hypotheses yourself.

Nobody checks whether you used AI. If you do, the only person who loses is you.

## Brief

`tally`'s CI has four tests that fail now and then, roughly one run in twenty. The team has added retries (`tests/support/retry`), and the build has been green since. For each test, find out why it is flaky, prove your diagnosis by making it fail every time (or pass every time, under a condition you name), then fix the root cause. At least one of the four is not a test problem. Tell us which, and what the defect is, as a finding record.

| | Test (Python · TypeScript) |
|---|---|
| 1 | `tests/test_statement_today.py` · `tests/statementToday.test.ts`: today's statement shows a new transfer |
| 2 | `tests/test_webhook_delivery.py` · `tests/webhookDelivery.test.ts`: worker delivers the pending webhook |
| 3 | `tests/test_worker.py` · `tests/worker.test.ts`: background worker delivers webhooks |
| 4 | `tests/test_balance_fresh.py` · `tests/balanceFresh.test.ts`: balance is fresh after a transfer with readers |

Remove the retries. Keep the tests and their names; fix them, don't delete them. A fix that makes a test pass by checking less is not a fix.

## Material

`python run.py start VER-07 --variant py` (or `VARIANT=ts`) creates `VER-07/build/<variant>/`: tally 1.1, which is tally 1.0 plus the team's latest changes (the balance now shows when money last moved), the four tests and the retries. `VER-07/build/changes.<variant>.diff` shows what changed since 1.0.

**This tree is yours to change**, tests and code. Run its suite with `python run.py run VER-07`, or one file with `python run.py run VER-07 tests/test_worker.py`. Knobs the suite already has:

- tests run in a random order; the seed is printed at the start, and `TALLY_TEST_SEED=<n>` repeats an order;
- `TALLY_TEST_RETRIES=1` turns the retries off while you work;
- `TALLY_TEST_RECEIVER_DELAY_MS=<ms>` makes the test webhook receiver slow to answer;
- `TZ=<zone>` sets the machine's time zone, as for any program.

Repeat a run with a shell loop, for example `for i in $(seq 50); do TALLY_TEST_RETRIES=1 python run.py run VER-07 … >/dev/null && echo pass || echo FAIL; done | sort | uniq -c`.

## Deliverables

- your fixes in `VER-07/build/<variant>/`, with the retries removed;
- `VER-07/flaky-report.md`: for each test, the hypothesis, the reproduction that makes it deterministic (command and environment), the root-cause fix and the evidence (how many runs passed); which one is not a test problem; why the retries made the team less safe;
- `VER-07/build/findings.yml`: a finding record for the defect in tally, with an exposing test in `VER-07/build/<variant>/tests/learner/` that fails on tally 1.1 as shipped. (Your own tree is fixed, so the checks don't run it; the grader runs it on the shipped build after you submit.)

## What the checks verify

Run `python run.py check VER-07` (about two minutes). With retries off, the checks run each test under the conditions a slow or distant CI runner produces: far-apart time zones, many test orders, a slow webhook receiver, and ten repeated runs of all four. They also run a stress test against your tree's server that only passes if the defect is fixed in the code, so weakening the test that found it doesn't help. And they read your report and finding record.

## What they can't judge

Whether your hypotheses came before your fixes, whether your reproductions really are deterministic, whether a fix is at the root cause or only avoids the conditions the checks happen to use, and why the race shows up about one run in twenty and not every time. Your reviewer covers these in a 20-minute explain-back focused on test 4.

## Submitting

`python run.py submit VER-07`, then open the pull request it prints and mark VER-07 submitted on the website.
