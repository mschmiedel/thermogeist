# SCN-OVR-001: An override sets the target; rules still win

**Spec:** OVR-003, RUL-030
**Test:** `tests/core/test_override.py::test_override_sets_target_rules_win`

## Initial state
Base 21 °C, central mode auto, override 23 °C set in Home Assistant.

## Steps
1. Decide.
2. A window is open for a minute.
3. Central mode stop.

## Expected result
- 1: reason `manual_override`, target 23 °C, parameters `value` 23 and `source` ha, no `until`;
  chain `21 → manual 23 = 23`.
- 2: reason `window_open`; the chain still shows the override.
- 3: reason `central_stop`, no target.

## Why it matters
What you set applies, but an open window or a stopped heating is never overruled by hand.
