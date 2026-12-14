# SCN-HOL-005: Holiday settings and their limits

**Spec:** RUL-052
**Test:** `tests/core/test_profiles.py::test_holiday_defaults`

## Initial state
No settings changed.

## Steps
1. Read the holiday settings for each heating type.
2. Check values at and beyond the limits.

## Expected result
- Setback 4 K and floor 15 °C for every heating type; heat-up time 24 h (heat pump), 8 h (boiler),
  4 h (direct electric).
- Floor 7 °C allowed, 6.5 °C not; setback 8 K allowed, 8.5 K not; heat-up time 73 h not.

## Why it matters
Sensible values without setup, and the floor never goes below frost protection.
