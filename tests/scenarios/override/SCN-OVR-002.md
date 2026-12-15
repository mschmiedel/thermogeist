# SCN-OVR-002: The plan signature changes with base and layers only

**Spec:** OVR-003
**Test:** `tests/core/test_override.py::test_plan_signature`

## Initial state
Base 21 °C, central mode auto.

## Steps
1. Compare the plan with the same inputs a day later.
2. Change the base to 21.5 °C.
3. Start a holiday.

## Expected result
- 1: same signature (time alone is no change).
- 2 and 3: a different signature each.

## Why it matters
An override ends exactly when the plan changes, never just because time passed.
