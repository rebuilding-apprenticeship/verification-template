# VER-05 · The three components

These are the contracts. The implementations you test are sealed (see the brief): you test what the
code promises, not how it's written. Amounts are integers in the currency's minor units, as everywhere in tally.

| Currency | Minor units |
|---|---|
| USD, EUR, GBP | 2 |
| JPY | 0 |
| KWD | 3 |

## `split_refund(amount, parts, currency)` · `splitRefund(amount, parts, currency)`

Splits a refund into `parts` instalments, used when a merchant refunds in stages.

- Returns a list of `parts` amounts, in minor units, whose sum equals `amount`.
- No part differs from another by more than one minor unit.
- The order of the parts is not specified.
- `parts` of zero or less, a negative `amount`, or a currency not in the table raises `ValueError` (Python) or throws `RangeError` (TypeScript).

## `paginate_statement(entries, page_size)` · `paginateStatement(entries, pageSize)`

Splits a statement's entries into pages for the mobile app.

- Returns a list of pages; each page is a list of entries, in the original order.
- The pages, joined end to end, are exactly `entries`: every entry once, in order.
- Every page except the last holds exactly `page_size` entries. No page is empty, so no entries gives no pages (`[]`).
- `page_size` below 1 raises `ValueError` / throws `RangeError`.
- Entries are opaque: any values.

## `normalize_display_name(s)` · `normalizeDisplayName(s)`

Cleans up an account's display name before it is stored.

1. Removes control and format characters (Unicode general categories `Cc` and `Cf`, such as `\n`, U+200B ZERO WIDTH SPACE, U+200D ZERO WIDTH JOINER).
2. Normalises the result to NFC.
3. Removes whitespace from both ends (Python `str.strip()`, JavaScript `String.prototype.trim()`).
4. Raises `ValueError` / throws `RangeError` if the result is empty or longer than 64 characters, counted in code points.

Everything else is kept as it is.
