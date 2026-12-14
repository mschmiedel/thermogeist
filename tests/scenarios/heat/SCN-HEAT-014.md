# SCN-HEAT-014: Opening point entered in the thermostat dialog

**Spec:** CTL-024, MDL-013, LRN-036, CTL-045
**Test:** `tests/ha/test_estimated_output.py::test_opening_point_from_the_dialog`

## Initial state
A house with a flow sensor at 40 °C and a living room at 20 °C with a Bosch thermostat
(700 W) whose valve reports 10 %.

## Steps
1. Read the estimated output and the radiator attributes.
2. Change the thermostat in the room dialog: *valve opens from* 7 %.
3. Read the estimated output again, and whether the room's learning key changed.

## Expected result
- Before: 0 W, `opening_point_pct` 10, `opening_point_source` `default`.
- After: more than 0 W, `opening_point_pct` 7, `opening_point_source` `entered`.
- The learning key changed (learning starts again); the hardware key did not (the controller
  keeps its state).

## Why it matters
The user knows from touching the radiator that a valve lets water through earlier than assumed;
the estimate must follow without treating the thermostat as new hardware.
