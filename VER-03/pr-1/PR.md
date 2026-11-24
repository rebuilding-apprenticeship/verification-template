# PR 1 · Paginate statements

**Author:** dana-k · **Reviewers:** you · **Base:** main (tally 1.0)

## Why

Statements for busy merchant accounts are getting big. One merchant had 41,000 entries last month and the statement response was 9 MB. The mobile app times out on it.

## What

- `GET /accounts/{id}/statement` accepts `page` and `page_size`. Pages are numbered from 1. `page_size` defaults to 100 and can be at most 500. Anything else is a 400 `invalid_page`.
- With either parameter present, the response gains `page`, `page_size`, `total_entries` and `has_more`, and `entries` holds only that page. `opening_balance`, `closing_balance`, `total_in` and `total_out` still describe the whole range, and each entry's `balance_after` is unchanged, so a page can be read on its own.
- Without `page` or `page_size` the response is exactly what it was, so existing clients don't change.
- Refactor, no behaviour change: the `from <= t < to` range filter moves into a small helper, `in_range`, so the API and the nightly worker build the range the same way. The worker uses `build_statement` too.

## Testing

Added `tests/test_pagination.py`: page size limits, totals across pages, and a page past the end. Existing tests pass.

## Notes for the reviewer

The page slicing is done in Python/TypeScript after the query, not with `LIMIT/OFFSET`, because the running balance needs every entry anyway. If that becomes slow we can move it into SQL with a window function later.
