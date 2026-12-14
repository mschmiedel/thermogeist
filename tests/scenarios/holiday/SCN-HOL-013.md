# SCN-HOL-013: Holiday type "set to", and the correction during the holiday

**Spec:** RUL-051, RUL-059, RUL-062, RUL-053
**Test:** `tests/core/test_correction.py::test_holiday_set_and_correction`

## Initial state
Holiday with an end in 5 days, heat-up 24 h, floor 15 °C, house correction −1 K.

## Steps
1. Holiday type *set to* 16 °C: decide for rooms with base 22 °C, 21 °C and 12 °C.
2. Holiday type *lower by* 4 K: decide for base 21 °C.
3. Advance to heating up: decide for base 21 °C.

## Expected result
- 1: 16, 16 and 12 °C; reason `holiday` with `kind` set, `target_c` 16, `correction_ignored_k` −1.
- 2: 17 °C: the correction is ignored while the holiday target applies.
- 3: 20 °C: while heating up, base and correction apply again.

## Why it matters
Either every room keeps its difference or all are the same, and the weather automation never
stacks on top of the holiday setback.
