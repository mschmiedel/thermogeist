# SCN-HOL-014: Holiday type "set to" in Home Assistant

**Spec:** RUL-059, RUL-051, RUL-052
**Test:** `tests/ha/test_correction.py::test_holiday_type_set`

## Initial state
A room with base setpoint 20 °C, central mode auto.

## Steps
1. Choose *Holiday type* *Set to* and *Holiday temperature* 17 °C.
2. Start a holiday without an end.
3. Reload the integration.

## Expected result
- 2: room target 17 °C, reason `holiday` with `kind` set and `target_c` 17; the house logbook
  entry says "all rooms 17 °C"; *Holiday setback active* has `kind` set.
- 3: the holiday type is still *Set to*.

## Why it matters
Some people want every room at the same holiday temperature; the choice must stay.
