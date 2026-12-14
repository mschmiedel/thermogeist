# SCN-HOL-003: Safety, stop, frost protection and windows win over the holiday

**Spec:** RUL-057
**Test:** `tests/core/test_holiday.py::test_precedence_over_holiday`

## Initial state
Central mode holiday, room setpoint 21 °C.

## Steps
1. A window has been open for 1 minute.
2. The room sensor has been silent for 7 hours.

## Expected result
- 1: reason `window_open`.
- 2: reason `safety_sensor_stale`.

## Why it matters
An open window still closes the valve, and a broken sensor is still reported during the holiday.
