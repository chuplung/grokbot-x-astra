# A real run

A small repo with a coupon change (`examples/demo-shop.diff`), reviewed with
`boss.py review demo-shop --base main`. 25 seconds. Output,
unedited except for the local path:

Coupon discounts are ten times too large, and 1-based pagination skips the first page. The patch also changes the precision of totals for callers that do not use coupons.

Full review comments:

- [P1] Divide the coupon percentage by 100 — cart.py:5-5
  On a $100 cart, `{"percent": 10}` produces a $0 total instead of $90, and any percentage above 10 makes the total negative. Divide by 100 instead of 10 to apply the stated percentage.

- [P1] Restore the 1-based page offset — cart.py:11-11
  `page(items, 1)` now starts at index 10 with the default page size, so it skips the first ten items and returns an empty page for a list of ten or fewer. Use `(n - 1) * size` so page 1 starts at index 0 as documented.

- [P2] Preserve the unrounded total when no coupon is supplied — cart.py:6-6
  The unconditional `round(s, 2)` changes existing no-coupon calls for prices with fractional cents. For example, one item priced at `1.234` previously totaled `1.234` but now totals `1.23`. Return the original sum when no coupon is supplied so adding optional coupon support does not discard precision for existing callers.