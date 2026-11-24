# VER-06 · Tests that lie

**AI policy: OFF** · ~5 hours · Competencies: C3 verification, C2 reading & explanation

## Why no tools here

Agents produce plausible tests quickly, and many of them assert nothing that matters. A suite of 200 green tests can give strong confidence and no protection. This exercise trains the core D5 skill: distrusting a passing test and checking whether it could fail. Checking whether a test can fail means breaking the code by hand and watching. You need to be able to do this without being told where to look.

Nobody checks whether you used AI. If you do, the only person who loses is you.

## Brief

The `transfers` module of `tally` has a suite of 25 tests (`tests/test_transfers_suite.py`, or `tests/transfers.test.ts`), all passing. Some of these tests are good. Some would pass no matter what the code did. Find the tests that lie.

For each one, **show it lying**: change the code under test so it is clearly wrong, and show that the test still passes. Then fix or replace the test so that it fails on your broken code and passes on the clean code. Finally, say which important behaviours of `transfers` are not protected by *any* test.

A test that lies isn't always a test with no assertions. Read what each test sets up, what it sends, what it asserts on, and whether it ran.

## Material

`python run.py start VER-06 --variant py` (or `VARIANT=ts`) creates `VER-06/suite/<variant>/`: tally with the suite added (`VER-06/suite/changes.<variant>.diff`).

- **The suite file is yours to change.** Fix tests in place or replace them; keep the ones that are good.
- **The rest of the tree is not.** Break the code to show a test lying, then put it back (`git checkout -- VER-06/suite/`, or keep a copy). The checks confirm the code is as shipped.
- Run the suite with `python run.py run VER-06`, or one test: `python run.py run VER-06 tests/test_transfers_suite.py -k same_account` (TypeScript: `T="--test-name-pattern='same account' tests/transfers.test.ts"`).

## Deliverables

- your fixed suite in `VER-06/suite/<variant>/`;
- `VER-06/lying-tests.md`: a row per lying test (why it lies, the code change that shows it, the fixed test); the important behaviours no test protected; a reflection on how you would spot each of these in a PR review in 30 seconds.

## What the checks verify

Run `python run.py check VER-06` (about a minute). The checks:

1. confirm the code under test is as shipped;
2. run your suite: it passes, every test runs, nothing is skipped;
3. run a mutation pass: the transfers code is broken in twelve different ways (sealed) and your suite is run against each. The suite as shipped notices three. Yours must notice at least eleven. You see the score, not which ones survive;
4. read `lying-tests.md`.

**After you submit**, your reviewer's grader matches the tests you named with the planted ones and runs each of your fixed tests against the change it should catch. Marking VER-06 submitted on the website shows you every planted pattern.

## What they can't judge

Whether each demonstration really shows the test lying, whether your fixed tests are the cheapest convincing ones, and whether the unprotected behaviours you listed are the ones that matter. Your reviewer covers these in a 25-minute explain-back.

## Submitting

`python run.py submit VER-06`, then open the pull request it prints and mark VER-06 submitted on the website.
