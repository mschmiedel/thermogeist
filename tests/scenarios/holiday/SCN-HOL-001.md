# SCN-HOL-001: Holiday target per room with floor

**Spec:** RUL-051, RUL-056
**Test:** `tests/core/test_holiday.py::test_holiday_target_per_room`

## Initial state
Central mode holiday without an end, holiday setback 4 K, holiday floor 15 °C.

## Steps
1. Decide for rooms with setpoints 22, 21, 17 and 12 °C.

## Expected result
- Targets 18, 17, 15 and 12 °C, reason `holiday` with `kind` shift, `setback_k` 4 and `floor_c` 15.
- No `until` parameter, because the holiday has no end.

## Why it matters
Warm rooms save the most, cool rooms are kept dry, and a room set low on purpose is not heated up.
