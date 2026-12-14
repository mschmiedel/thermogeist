# SCN-HOL-010: An end in the past means no end

**Spec:** RUL-050
**Test:** `tests/ha/test_holiday.py::test_end_in_the_past_means_no_end`

## Initial state
A room; *Holiday until* set to a time that is now 1 h in the past.

## Steps
1. Central mode holiday, then 30 days pass.
2. Set an end in 3 days, then press *Holiday: no end date*.

## Expected result
- 1: *Holiday until* is cleared at once; after 30 days still `holiday`.
- 2: *Holiday until* and *Heating up from* unknown again.

## Why it matters
An old date left over from the last holiday does not end a new one at once.
