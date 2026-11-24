# VER-08 · Defect hunt II: D3 and concurrency

**AI policy: OFF** · ~8 hours (three hunts) · Competencies: C3 verification, C1 mental models, C2 reading & explanation

## Why no tools here

D3 and D4 defects are invisible in the diff. To find them, you have to reason about the parts of the system the diff does not touch and deliberately build the conditions under which they fail: concurrent requests, retries, a particular day, a crash between two statements. This is where the Fundamentals work on concurrency and storage pays off. An agent will read the diff and agree with it, because the diff is fine on its own. Building the breaking condition is the skill.

Nobody checks whether you used AI. If you do, the only person who loses is you.

## Brief

Three pull requests against `tally`. Each looks correct on reading, and each passes its tests. Each contains at least one D3 or D4 defect: one that comes from an interaction with another component (the database, the cache, the worker), or one that appears only under specific conditions (concurrency, retries, a particular time). Classes in play this round include `CACHE`, `RACE`, `ISO`, `IDEM` and `TIME`.

For each PR, **write a short verification plan before you start hunting**: what would have to be true for this change to be right, and how would you check each claim? Then hunt. Submit a finding record for every defect you find, each with an exposing test. Finish each PR with a verdict: ship, don't ship, or ship with conditions, and a paragraph saying why and what risk remains.

Read beyond the diff: the callers, the schema, the cache, and the configuration (what isolation level does tally's Postgres run at? What does the worker's clock come from?) are part of the code.

## Material

`python run.py start VER-08 --variant py` (or `VARIANT=ts`) creates, for each PR, a tree with the PR applied to tally:

| | |
|---|---|
| `VER-08/pr-N/PR.md` | the pull request description |
| `VER-08/pr-N/changes.py.diff`, `changes.ts.diff` | the diff |
| `VER-08/pr-N/<variant>/` | tally with the PR applied. Run its suite with `python run.py run VER-08 --pr N` |
| `VER-08/pr-N/<variant>/tests/learner/` | **yours**: your exposing tests, written like the PR's own tests (same fixtures) |
| `VER-08/pr-N/plan.md` | your verification plan and verdict |
| `VER-08/pr-N/findings.yml` | your finding records |

Each `tests/learner/` starts with a helpers file (`hunt_helpers.py` or `huntHelpers.ts`), yours to use or change:

- `together(n, call)`: start n calls at the same instant, behind a barrier;
- `sessions(database_url, 2)`: two Postgres sessions you step through by hand, to force one interleaving;
- `run_worker(settings, now)`: one worker pass at an instant you choose (a controllable clock);
- `backdate(db, account, t)`: move an account and its entries to an instant, so the worker can be run for that day.

**An exposing test for a race must fail every time**, not one run in three. The checks run it five times, and the grader five more on each build. If yours is flaky, make the overlap certain: more simultaneous requests, a barrier, or two sessions stepped by hand.

Leave the rest of each tree as it is. The PR's own tests pass, as they did when it was opened.

## Deliverables

For each of `VER-08/pr-1`, `pr-2`, `pr-3`:

- `plan.md`: verification plan (a page at most: claims, how you'll check each, which first) and verdict with a one-paragraph justification;
- `findings.yml`, with an exposing test for each finding you can test;
- your exposing tests in the PR's `tests/learner/`.

## What the checks verify

Run `python run.py check VER-08`. The checks:

1. confirm each PR's tree is exactly as shipped, apart from `tests/learner/`;
2. find a plan with at least three claims, each with how you'll check it, and a verdict with a justification;
3. read each `findings.yml`: well formed, at least one finding, real locations;
4. run each exposing test five times on the PR as shipped: it must fail every time, and each PR needs at least one.

**After you submit**, your reviewer runs the grader: each exposing test runs five times against the clean build and against builds with only one planted defect. A finding is confirmed when its test fails on the defective build and passes on the clean one every time. Marking VER-08 submitted on the website then shows you every planted defect and why it was hard to see.

## What they can't judge

Whether your plan drove the hunt or was written afterwards, whether your explanation names the interleaving or condition that causes the failure (and why the existing tests couldn't see it), and whether your verdict states the risk that remains. Your reviewer covers these in an async review and a 30-minute explain-back on your most complex finding.

## Submitting

`python run.py submit VER-08`, then open the pull request it prints and mark VER-08 submitted on the website.
