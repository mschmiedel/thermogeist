# SCN-HOL-007: Heating up and automatic end

**Spec:** RUL-053, RUL-054
**Test:** `tests/ha/test_holiday.py::test_heating_up_and_end`

## Initial state
A room with setpoint 20 °C, heat pump (heat-up time 24 h), *Holiday until* in 3 days.

## Steps
1. Central mode holiday.
2. Advance to 1 minute before the heating up, then 2 minutes more.
3. Advance to the end.

## Expected result
- 1: *Heating up from* is 24 h before the end.
- 2: reason `holiday`, then `holiday_preheat` with target 20 °C and a logbook entry.
- 3: central mode `auto`, reason `setpoint`, *Holiday until* and *Heating up from* unknown, a
  logbook entry.

## Why it matters
Nobody has to remember to switch the heating back on.
