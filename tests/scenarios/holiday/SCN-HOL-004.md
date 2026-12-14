# SCN-HOL-004: A thermostat turned during the holiday sets the room's holiday target

**Spec:** RUL-055
**Test:** `tests/core/test_holiday.py::test_manual_target_during_holiday`

## Initial state
Holiday ends in 3 days, heat-up time 24 h, room setpoint 21 °C, set to 19 °C at the thermostat.

## Steps
1. Decide during the holiday.
2. Repeat with 10 °C at the thermostat.
3. Decide when heating up has started.

## Expected result
- 1: reason `holiday`, target 19 °C, parameter `manual` 19.
- 2: target 10 °C.
- 3: reason `holiday_preheat`, target 21 °C: the room setpoint applies again.

## Why it matters
Someone at the thermostat gets what they turned to, and the room is still warm after the holiday.
