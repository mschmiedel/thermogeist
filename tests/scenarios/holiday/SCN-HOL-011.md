# SCN-HOL-011: Signal for the heat generator

**Spec:** RUL-058
**Test:** `tests/ha/test_holiday.py::test_signal_for_the_heat_generator`

## Initial state
A room; heat pump (heat-up time 24 h); central mode auto.

## Steps
1. *Holiday until* in 3 days, central mode holiday.
2. Advance to 1 minute before the heating up, then 2 minutes more.
3. Press *Holiday: no end date*, then central mode auto.

## Expected result
- Before 1: *Holiday setback active* off.
- 1: on, with `setback_k` 4, `until` and `preheat_from` 24 h before it.
- 2: on, then off at the start of the heating up while the central mode is still holiday.
- 3: on again (a holiday without an end has no heating up), off with auto.

## Why it matters
An automation can lower the heat pump's curve during the holiday and give it the full flow back
in time for heating up, so it neither cycles all week nor leaves the house cold on arrival.
