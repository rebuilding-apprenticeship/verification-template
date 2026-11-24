# Daily statements in the customer's time zone

**Author:** leah-m · **Reviewers:** you · **Base:** main (tally 1.0)

## Why

CS-118: customers outside the UK read their daily statement as "yesterday", and it isn't. A customer in New York who pays for dinner at 9 pm sees it on the *next* day's statement, because the worker cuts days at midnight UTC. Support gets about thirty tickets a week about "missing" payments that are really on the wrong day.

## What

- Accounts have a `timezone` (an IANA name such as `America/New_York`). `POST /accounts` accepts it; it defaults to `UTC`, so existing accounts and clients are unchanged. Unknown zones are 400 `invalid_timezone`.
- Migration `002_account_timezone.sql` adds the column with a default.
- The worker's nightly statement now covers the previous whole day **in the account's time zone**: from local midnight to local midnight, stored as UTC instants as before. The statement body records the zone.
- The statement API (`GET /accounts/{id}/statement`) is unchanged: its `from`/`to` are still UTC dates or explicit timestamps.

## Testing

`tests/test_statement_timezone.py`: zone stored and defaulted, unknown zone rejected, a New York account's statement covers 04:00Z to 04:00Z and includes an entry made at 23:00 local, UTC accounts unchanged. Existing worker tests pass.

## Notes for the reviewer

`statement_period` now takes the zone. I kept the "previous day" logic the same shape as before (end at today's midnight, start one day earlier), just in local time instead of UTC.
