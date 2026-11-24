# Speed up balance reads

**Author:** jun-h · **Reviewers:** you · **Base:** main (tally 1.0)

## Why

PERF-19: `GET /accounts/{id}/balance` is our most-called endpoint (the apps poll it), and for merchant accounts with years of history the `SUM` over `ledger_entries` takes 40–90 ms when the cache is cold. The cache helps until it doesn't: every payment into a busy merchant invalidates it, so the hottest accounts are exactly the ones that miss.

Separately, INC-044: payments into one very busy merchant account queued behind each other, because every transfer locks both the payer's and the payee's account rows.

## What

- Migration `002_account_balance.sql` adds `accounts.balance`, backfilled from the ledger.
- `ledger.post` keeps it up to date: every transfer and refund writes both accounts' new balances in the same transaction as the ledger entries.
- `GET /accounts/{id}/balance` reads the column: one indexed row, no `SUM`, no cache.
- Transfers lock only the account they debit. The overdraft check is about the payer, and the payer's row is still locked, so two payments from one account still can't overdraw it. The payee's row is read without a lock, which removes the queue behind busy merchants. Refunds are unchanged (they still lock both rows).

## Testing

`tests/test_balance_column.py`: the column matches the ledger after transfers and refunds; twelve concurrent payments from one funded account still leave exactly ten through and a zero balance. Existing tests (including the concurrency test) pass.

## Notes for the reviewer

`ledger.balance()` (the `SUM`) is still there for statements and the overdraft check; I'll remove the Redis balance cache in a follow-up once this has been in production for a week.
