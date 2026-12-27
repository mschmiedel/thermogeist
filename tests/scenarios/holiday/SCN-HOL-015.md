# SCN-HOL-015: A restart during the holiday shows no other target

**Spec:** RUL-003, RUL-058, OVR-012
**Test:** `tests/ha/test_restart.py::test_restart_during_holiday`

## Initial state
A room with base setpoint 20 °C, holiday active (setback 4 K).

## Steps
1. Restart Thermogeist and record every state it writes.
2. Set 19 °C by hand and restart again.

## Expected result
- 1: the climate entity only ever shows 16 °C, *Holiday setback active* is never off, the central
  mode is never anything but *Holiday*.
- 2: the climate entity only ever shows 19 °C.

## Why it matters
Seen in a real house: at every restart all rooms showed their base setpoint for 0.2 seconds, and
*Holiday setback active* went off and on, which can switch the heat pump back to its normal curve.
