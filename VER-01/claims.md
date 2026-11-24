# Twelve claims about tally

Each claim is something the team believes about tally 1.0 (the code in `tally/`). For each one,
decide the cheapest level of test that would convince you it holds.

1. **Refunds never exceed the original transfer**, however many partial refunds are made.
2. **A transfer is rejected if the source balance would go below its overdraft limit**, even under concurrent requests.
3. **A statement's totals equal the sum of its ledger entries for the period**: `closing_balance - opening_balance = total_in - total_out`, and both equal the sum of the entries' amounts.
4. **A user cannot read another user's balance.**
5. **Balance reads are served within 50 ms at p99 at 200 requests per second.**
6. **The nightly job can be run again after a crash without sending a webhook twice** once it has been delivered.
7. **A transfer of zero, or of a negative amount, is rejected.**
8. **Retrying a transfer with the same `Idempotency-Key` moves the money once** and returns the original transfer.
9. **The balance read right after a refund includes the refund.**
10. **`split_refund(amount, parts, currency)` returns parts that sum to `amount` and differ by at most one minor unit.**
11. **Rate limiting is per owner**: once Alice is over her limit she gets 429, and Bob is unaffected.
12. **In normal operation, a webhook receiver gets each event within a minute of the change.**

Levels to choose from: **unit**, **unit with real collaborator**, **integration** (real Postgres
and/or Redis), **concurrency harness**, **end-to-end**, **load test**, **observe in production**.
A claim can need two levels; say so.
