# SCN-OVR-005: Overrides survive a restart and take over old holiday overrides

**Spec:** OVR-003
**Test:** `tests/ha/test_override.py::test_override_survives_restart`

## Initial state
A room with base setpoint 20 °C and an override of 22 °C.

## Steps
1. Reload the integration.
2. Store an old-style holiday room override (18 °C, from version 0.31), reload.

## Expected result
- 1: still `manual_override` with 22 °C.
- 2: `manual_override` with 18 °C.

## Why it matters
An update or restart never silently drops what someone set by hand.
