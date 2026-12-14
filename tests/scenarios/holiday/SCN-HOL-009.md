# SCN-HOL-009: Restarts during the holiday

**Spec:** RUL-050, RUL-054
**Test:** `tests/ha/test_holiday.py::test_holiday_ends_after_a_restart_past_its_end`

## Initial state
A room with setpoint 20 °C, holiday until in 3 days, heat-up time 24 h.

## Steps
1. Home Assistant is off and starts again 12 h before the end.
2. It is off again and starts 12 h after the end.

## Expected result
- 1: central mode still `holiday`, reason `holiday_preheat`.
- 2: central mode `auto`, reason `setpoint`.

## Why it matters
An update or power cut never leaves the house in holiday mode after you are back.
