# tally 1.0

A small wallet and ledger service. Every verification exercise runs against it, so it's worth an
hour of reading before VER-01. It exists in two languages with the same behaviour:
`py/` (FastAPI, psycopg, redis-py) and `ts/` (Fastify, pg, ioredis).

## Running it

```
python run.py tally --variant py         # http://127.0.0.1:8080, tokens in tally/dev-tokens.json
python run.py test --variant py          # tally's own test suite
```

```
curl -s -X POST localhost:8080/accounts -H 'Authorization: Bearer admin-token' \
  -H 'content-type: application/json' -d '{"currency":"USD","display_name":"Treasury","overdraft_limit":100000000}'
```

## The model

- **Money** is always an integer number of the currency's minor units: cents for USD, EUR and
  GBP; yen for JPY (no minor units); fils for KWD (three). `1234` is 12.34 USD, 1234 JPY, 1.234 KWD.
- **Accounts** belong to an owner and have one currency and an `overdraft_limit` (0 unless an
  admin sets it). A balance may go down to `-overdraft_limit` and no further.
- **Transfers** move money between two accounts in the same currency. Each one writes a row in
  `transfers` and two rows in `ledger_entries` (double entry): `-amount` on the source,
  `+amount` on the destination. The ledger always sums to zero.
- **Refunds** send some or all of a transfer back. They are transfers too (`kind = 'refund'`,
  `refund_of` set). The total refunded never exceeds the original.
- **Balances** are the sum of an account's ledger entries, cached in Redis for 30 s and
  invalidated after every transfer or refund that touches the account.
- **Auth:** `Authorization: Bearer <token>`. The tokens file maps each token to an owner and a role.
  Users act on their own accounts; admins on any.
- **Rate limit:** 600 requests per owner per minute (fixed one-minute windows in Redis), then 429.
- **Webhooks:** every transfer and refund writes an event to an outbox table in the same
  transaction, for each owner involved who has a webhook URL. The worker delivers them, retrying
  failures after 10, 20, 40, 80 s and giving up after 5 attempts. Delivery is at least once and
  **not ordered**: receivers use `X-Tally-Delivery` and the event's own timestamps, not arrival order.
- **Statements:** the worker writes one statement per account for each UTC day, once.

## API

Errors are `{"error": {"code": "...", "message": "..."}}`. Timestamps are UTC, to the millisecond,
like `2026-11-16T09:30:00.123Z`.

| Endpoint | Who | Notes |
|---|---|---|
| `POST /accounts` `{currency, display_name, owner?, overdraft_limit?}` | any user (own accounts, no overdraft); admin (anyone, any overdraft) | 201. `display_name` is NFC-normalised and trimmed, 1–64 characters. Errors: 400 `invalid_currency`, `invalid_display_name`; 403 `forbidden` |
| `POST /transfers` `{from_account, to_account, amount, currency?, reference?}` | owner of `from_account`, or admin | 201. Optional `Idempotency-Key` header (see below). Errors: 400 `invalid_amount`, `same_account`, `currency_mismatch`, `invalid_reference` (over 140 characters); 403; 404 `account_not_found`; 422 `insufficient_funds` |
| `GET /accounts/{id}/balance` | owner or admin | `{account_id, currency, balance, as_of}` |
| `GET /accounts/{id}/statement?from&to` | owner or admin | Entries with `from <= created_at < to`. `from`/`to` are dates (midnight UTC) or timestamps with an offset; default: the 30 days up to now. `{opening_balance, closing_balance, total_in, total_out, entries: [{id, transfer_id, kind, amount, counterparty, reference, created_at, balance_after}]}`. 400 `invalid_range` |
| `POST /refunds` `{transfer_id, amount, reason?}` | owner of the transfer's destination (the payee), or admin | 201 `{id, transfer_id, amount, currency, refunded_total, remaining, created_at}`. Optional `Idempotency-Key`. 404 `transfer_not_found`; 422 `refund_exceeds_transfer`, `insufficient_funds` |
| `GET /healthz` | anyone | `{"ok": true}` |

**Idempotency.** A request with an `Idempotency-Key` header (1–255 characters) is remembered per
owner, in the same transaction as the money movement. Repeating it returns the first response
(with `Idempotent-Replayed: true`) and moves no money. The same key with a different body is 422
`idempotency_key_reused`. A request that failed doesn't use up its key.

## Worker

```
python -m tally worker                          # loops: statements, then webhook deliveries
python -m tally worker --once --now 2026-03-02  # one pass, as if it were that instant
node --experimental-strip-types src/main.ts worker --once
```

## Configuration (environment)

`DATABASE_URL`, `REDIS_URL`, `TALLY_REDIS_PREFIX` (`tally:`), `TALLY_TOKENS_FILE`,
`TALLY_RATE_LIMIT_PER_MINUTE` (600), `TALLY_BALANCE_TTL_SECONDS` (30),
`TALLY_WEBHOOK_TIMEOUT_SECONDS` (5). Tests use `TALLY_TEST_POSTGRES` and `TALLY_TEST_REDIS`
(defaults: Postgres on localhost:5432 as postgres/postgres, Redis on localhost:6379, as in a codespace) and create their own database and key prefix.

## Code map

| | Python (`py/tally/`) | TypeScript (`ts/src/`) |
|---|---|---|
| HTTP routes | `app.py` | `app.ts` |
| accounts, transfers, refunds | `accounts.py`, `transfers.py`, `refunds.py` | same names `.ts` |
| double entry, locking | `ledger.py` | `ledger.ts` |
| idempotency keys | `idempotency.py` | `idempotency.ts` |
| statements | `statements.py` | `statements.ts` |
| cache and rate limit | `cache.py` | `cache.ts` |
| webhooks, worker | `webhooks.py`, `worker.py` | `webhooks.ts`, `worker.ts` |
| money, auth, time | `money.py`, `auth.py`, `clock.py` | same names `.ts` |
| schema | `migrations/001_init.sql` | same file |
| tests | `tests/` (pytest) | `tests/` (node:test) |
