# SCN-HOL-002: Heating up starts exactly one heat-up time before the end

**Spec:** RUL-053, RUL-054
**Test:** `tests/core/test_holiday.py::test_heating_up_before_the_end`

## Initial state
Holiday ends in 3 days, heat-up time 24 h, room setpoint 21 °C.

## Steps
1. Decide 1 s before the heating up starts.
2. Decide at the start of the heating up.
3. Decide at the end.

## Expected result
- 1: reason `holiday`, target 17 °C.
- 2: reason `holiday_preheat`, target 21 °C, parameter `until`.
- 3: reason `setpoint`, target 21 °C (the house switches back to auto).

## Why it matters
The house is warm on arrival, and a late switch-back never leaves rooms cold.
