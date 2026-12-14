# SCN-HOL-008: Turning a thermostat during the holiday

**Spec:** RUL-055, RUL-054, OVR-003
**Test:** `tests/ha/test_holiday.py::test_thermostat_turned_during_holiday`

## Initial state
A room with setpoint 20 °C and a controlled Bosch thermostat, central mode holiday.

## Steps
1. Turn the thermostat to 19 °C (21 s debounce).
2. Turn it to 10 °C.
3. Central mode auto, then holiday again.

## Expected result
- 1: target 19 °C, reason `manual_override` with `value` 19; the climate entity shows 19 °C with
  `base_setpoint` 20 and `override` 19; logbook entry "until the next change".
- 2: target 10 °C.
- 3: target 20 °C, override gone with a logbook entry ("the plan changed"), then 16 °C again.

## Why it matters
A house sitter gets what they turned to, and nothing is left behind for after the holiday.
