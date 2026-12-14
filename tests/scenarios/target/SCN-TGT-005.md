# SCN-TGT-005: The house correction entity in Home Assistant

**Spec:** RUL-062, OVR-003
**Test:** `tests/ha/test_correction.py::test_correction_entity`

## Initial state
A room with base setpoint 20 °C, central mode auto, an override of 22 °C.

## Steps
1. Set *Temperature correction* to −1 K.
2. Reload the integration.
3. Start a holiday (type *lower by*, 4 K).

## Expected result
- 1: the override ends ("the plan changed"); climate shows 19 °C, reason `setpoint` with
  `correction_k` −1, chain `20 → correction -1 K = 19`.
- 2: the correction is still −1 K, climate 19 °C.
- 3: target 16 °C (correction ignored), reason parameter `correction_ignored_k` −1.

## Why it matters
A weather automation writes one value for the house, it survives restarts and never deepens the
holiday setback.
