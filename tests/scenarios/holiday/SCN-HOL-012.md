# SCN-HOL-012: The logbook says what the holiday does

**Spec:** RUL-050
**Test:** `tests/ha/test_holiday.py::test_logbook_says_what_the_holiday_does`

## Initial state
A house with default holiday settings (4 K, 15 °C, heat pump: 24 h heat-up time).

## Steps
1. Central mode holiday without an end.
2. Central mode auto, *Holiday until* in 3 days, central mode holiday again.

## Expected result
- 1: exactly one house logbook entry: no end date, rooms 4 K lower, not below 15 °C.
- 2: exactly one entry with the end, 4 K, 15 °C and the start of heating up 24 h before the end.

## Why it matters
One glance at the logbook shows that the house was lowered, how far and until when.
