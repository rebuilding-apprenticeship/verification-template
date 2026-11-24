# PR 2 · Display amounts, and a per-transfer limit

**Author:** sam-o · **Reviewers:** you · **Base:** main (tally 1.0)

## Why

Two tickets:

- SUP-212: the support team reads raw minor units off the API and keeps getting KWD wrong ("is 1500 fifteen dinars or one and a half?"). They asked for human-readable amounts next to the numbers.
- COMP-37: compliance wants a hard cap on any single transfer: **one million in major units**, in every currency (1,000,000.00 USD, 1,000,000 JPY, 1,000,000.000 KWD). Larger movements go through a manual process.

## What

- `GET /accounts/{id}/balance` adds `balance_display`, e.g. `"12.34"`.
- Statements add `opening_balance_display` and `closing_balance_display`, and each entry adds `amount_display`.
- Display strings use the currency's own number of decimal places: `"1234"` for JPY, `"1.234"` for KWD. No currency symbol (the apps add it).
- `POST /transfers` rejects an amount above the cap with 422 `limit_exceeded`. The check runs after the currency check and before the balance check.

## Testing

`tests/test_display_amounts.py`: USD balance display, JPY display with no decimals, a USD transfer over the limit. Existing tests pass.

## Notes for the reviewer

The numbers themselves are unchanged; the display strings are extra fields, so nothing that parses amounts should break.
