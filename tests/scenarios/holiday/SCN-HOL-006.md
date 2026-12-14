# SCN-HOL-006: The holiday reaches rooms and thermostats

**Spec:** RUL-005, RUL-050, RUL-051, RUL-056
**Test:** `tests/ha/test_holiday.py::test_holiday_reaches_rooms_and_thermostats`

## Initial state
A room with setpoint 20 °C and a controlled Bosch thermostat.

## Steps
1. Central mode holiday, one minute later.

## Expected result
- Reason `holiday`, target sensor 16 °C.
- The room's climate entity still shows 20 °C, with `effective_target` 16 and `active_reason`
  `holiday`.
- The thermostat gets 16 °C as setpoint.

## Why it matters
The thermostat display tells the truth, and the dashboard keeps the setpoint for after the holiday.
