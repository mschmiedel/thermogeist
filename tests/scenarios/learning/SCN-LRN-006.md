# SCN-LRN-006: Another valve setting starts learning again

**Spec:** LRN-036, CTL-036
**Test:** `tests/ha/test_learning.py::test_other_valve_setting_starts_learning_again`

## Initial state
Heat-pump house, a room with a Sonoff thermostat and 30 stored quiet hours (settled at 50 %).
House setting "Valve flow at 20 %" at its default 30 %.

## Steps
1. Set "Valve flow at 20 %" to 50 %.
2. Reload the integration.

## Expected result
- 1: the learned demand is `learning` again, the observations are gone, the feed-forward is
  lower than before (the same heat needs a smaller opening).
- 2: still `learning`: the stored observations belong to the old setting and are not loaded.

## Why it matters
Every observation compares the estimated radiator output with the demand. Measured with another
valve curve it would correct the room twice.
