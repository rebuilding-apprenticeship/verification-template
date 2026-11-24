# VER-01 · Where should this be tested?

<!-- One row per claim in VER-01/claims.md. Level: one of unit, unit with real collaborator,
     integration, concurrency harness, end-to-end, load test, observe in production (two levels
     are fine, e.g. "concurrency harness + load test"). Keep each cell to a sentence or two.
     Replace every … with your words. -->

## Levels

| # | Claim | Level | Why this is the cheapest level that would convince me | What a test at the wrong level would miss or cost |
|---|---|---|---|---|
| 1 | Refunds never exceed the original transfer | … | … | … |
| 2 | Overdraft holds under concurrent transfers | … | … | … |
| 3 | Statement totals equal the sum of entries | … | … | … |
| 4 | A user can't read another user's balance | … | … | … |
| 5 | Balance reads p99 < 50 ms at 200 rps | … | … | … |
| 6 | Nightly job rerun after a crash doesn't resend | … | … | … |
| 7 | Zero or negative transfers rejected | … | … | … |
| 8 | Idempotent retry moves money once | … | … | … |
| 9 | Balance after a refund includes it | … | … | … |
| 10 | split_refund sums and spreads correctly | … | … | … |
| 11 | Rate limiting is per owner | … | … | … |
| 12 | Webhooks arrive within a minute | … | … | … |

## My three tests
<!-- Which three claims you implemented, where each test is, and the level it runs at. -->
…

## Reflection
<!-- At most 200 words. What was hardest to decide? Where would a test at the wrong level have
     looked fine and proved nothing? -->
…
