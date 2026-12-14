# SCN-OVR-004: A changed base ends the override

**Spec:** OVR-003, OVR-012
**Test:** `tests/ha/test_override.py::test_base_change_ends_override`

## Initial state
A room with base setpoint 20 °C and an override of 22 °C.

## Steps
1. Set the base setpoint entity to 21 °C.

## Expected result
- The override ends with the logbook entry "the plan changed"; climate shows 21 °C.

## Why it matters
Whoever sets a new base wants it to apply now.
