# VER-01 · Where should this be tested?

**AI policy: OFF** · ~4 hours · Competencies: C3 verification, C1 mental models

## Why no tools here

Most bad test suites come from testing at the wrong level, not from too few tests. Mocking the thing whose behaviour you are claiming hides the defect, and testing a rounding rule end to end makes the suite slow and vague. An agent will happily write fifty tests at whatever level it was nudged towards. The judgement being trained is the choice of level, and that has to be yours before you can check an agent's choice.

Nobody checks whether you used AI. If you do, the only person who loses is you: you'd hand in someone else's choices and never find out whether you can make them.

## Brief

`VER-01/claims.md` lists twelve claims about `tally`. For each one, decide at which level you would test it: unit, unit with a real collaborator, integration with real Postgres/Redis, concurrency harness, end-to-end, load test, or "observe in production". Say in one or two sentences why that level is the cheapest one that would convince you, and what a test at the *wrong* level would miss or cost.

Then implement tests for any three claims, at the levels you chose. Claims 5 (latency under load) and 12 (delivery time in normal operation) can't be checked by a test in this repository; if you'd test them, say how in your table and implement three others.

Before you start, read `tally/README.md` and skim the code and its tests. You'll use this service for the rest of the track.

## Material

`python run.py start VER-01 --variant py` (or `VARIANT=ts`) creates `VER-01/test-levels.md` and `tally/<variant>/tests/learner/`.

| | Python | TypeScript |
|---|---|---|
| tally | `tally/py/` (FastAPI, psycopg, redis-py) | `tally/ts/` (Fastify, pg, ioredis) |
| unit runner | pytest | `node:test` |
| real Postgres and Redis per test session | `tests/conftest.py` fixtures: `client`, `base_url`, `make_account`, `fund`, `db`, `redis_client`, `settings` | `tests/helpers.ts` |
| concurrency harness with a barrier | `tests/support/concurrency.py`: `run_together(calls)` | `tests/support/concurrency.ts`: `runTogether(calls)` |
| load test skeleton | `tally/load/balance.k6.js` (k6 isn't installed; you don't need to run it) | same file |
| your tests | `tally/py/tests/learner/test_*.py` | `tally/ts/tests/learner/*.test.ts` |

Run your tests with `python run.py run VER-01` (needs Postgres and Redis; `python run.py doctor` checks them). Name each test after its claim: `test_claim2_…` in Python, `test("claim 2: …")` in TypeScript.

## Deliverables

- `VER-01/test-levels.md`: the twelve-row table (claim, level, reason, what the wrong level would miss), which three tests you wrote, and a reflection of at most 200 words
- three tests (or more) in `tests/learner/`, one or more per claim, each named after its claim

## What the checks verify

Run `python run.py check VER-01`. The checks:

1. find all twelve rows, each with a level from the list above, a reason and what the wrong level would miss, in your words;
2. find "My three tests" and a reflection of at most 200 words;
3. find tests for at least three different claims (not 5 or 12), each labelled with its claim;
4. run them against tally three times: they must pass every time;
5. for each claim you tested, build a deliberately broken tally in which that claim is false, and run that claim's tests on it: at least one must fail. These broken builds are sealed in `course/checks/ver01/mutants.sealed`. Don't decode it: knowing what's broken turns this into a different exercise.

## What they can't judge

Whether the levels you chose are sensible, whether your reasons hold, which claims need two levels, and whether each test really runs at the level you said. Your reviewer covers these in an async review of `test-levels.md` and a 20-minute explain-back on your three tests. If you're sure a test is right and the broken build doesn't touch what it checks, say so in your pull request.

## Submitting

`python run.py submit VER-01`, then open the pull request it prints and mark VER-01 submitted on the website.
