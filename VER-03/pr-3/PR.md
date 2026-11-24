# PR 3 · Support role for the help desk

**Author:** lee-m · **Reviewers:** you · **Base:** main (tally 1.0)

## Why

The help desk can't see a customer's balance or statement without asking someone with an admin token, and we don't want to hand out admin tokens (admins can move money). Ticket SUP-198.

## What

- A new role, `support`. In the tokens file: `"role": "support"`. Support can **read** any account's balance and statement. Support **cannot** move money, issue refunds, or open accounts for other people. Everything else is unchanged: users act on their own accounts, admins on any.
- Access checks move out of `auth.require_owner` into a new module, `access`, with two helpers: `can_read` (balances, statements) and `can_write` (moving money out of an account). Each route now says which one it needs, which should make the next role easier to add. `require_owner` is removed.
- Webhooks: when a receiver answers with an error status, we now keep the first 200 characters of its response body in `last_error`. Support kept asking customers what their endpoint said.

## Testing

`tests/test_support_role.py`: support can read a balance; support can't open an account for someone else. Existing tests pass, including the 403 for reading someone else's balance.

## Notes for the reviewer

No schema change. The tokens file format is the same; `support` is just a new role value.
