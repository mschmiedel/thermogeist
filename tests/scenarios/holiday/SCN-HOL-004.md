# SCN-HOL-004: A thermostat turned during the holiday sets the room's holiday target

**Spec:** RUL-055, OVR-003
**Test:** `tests/core/test_holiday.py::test_manual_target_during_holiday`

## Initial state
Holiday ends in 3 days, heat-up time 24 h, room setpoint 21 °C, set to 19 °C at the thermostat.

## Steps
1. Decide during the holiday.
2. Repeat with 10 °C at the thermostat.
3. Compare the plan during the holiday with the plan when heating up has started.

## Expected result
- 1: reason `manual_override`, target 19 °C, parameters `value` 19, `source` device and `until`
  the start of heating up; the chain ends with `manual 19`.
- 2: target 10 °C.
- 3: the plans differ (holiday vs. heating up), so the override ends when heating up starts.

## Why it matters
Someone at the thermostat gets what they turned to, and the room is still warm after the holiday.
