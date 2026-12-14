# SCN-TGT-001: Shift, set and limit in order

**Spec:** RUL-060
**Test:** `tests/core/test_target.py::test_layers_apply_in_order`

## Initial state
Base 21 °C.

## Steps
1. Apply: shift −4 K, at least 15 °C, at most 21 °C.
2. Apply: shift −4 K, set 16 °C, at least 15 °C.
3. Apply: shift −8 K, at least 15 °C.

## Expected result
- 1: 17 °C; the two limits did not change anything.
- 2: 16 °C; the set replaced 17, the limit did not change anything.
- 3: 15 °C; the floor changed 13 to 15.

## Why it matters
Each layer does one simple thing, and the steps show which one decided.
