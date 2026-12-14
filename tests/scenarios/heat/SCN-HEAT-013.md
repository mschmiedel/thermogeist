# SCN-HEAT-013: A thermostat's own opening point shifts the valve curve

**Spec:** CTL-024, CTL-036, MDL-013, CTL-030
**Test:** `tests/core/test_valve.py::test_own_opening_point_shifts_the_curve`

## Initial state
Flow 40 °C, room 20 °C, no return sensor (5 K spread assumed), default valve setting (30 %).
One radiator of 400 W at 75/65/20 °C.

## Steps
1. Heat share at 10 % valve with the default opening point and with an opening point of 7 %.
2. Heat share at 5 % valve with an opening point of 7 %, and at 100 %.
3. Estimated output of two radiators at 10 % valve: one with the default, one with 7 %.
4. Feed-forward for a room whose radiators have opening points 5 % (300 W) and 10 % (100 W).

## Expected result
- 10 % valve: 0 with the default; clearly above 0 with 7 % (a lukewarm radiator).
- 5 % valve with 7 %: 0; 100 %: the full output.
- Estimate: the radiator with 7 % gives heat at 10 %, the one with the default 0 W.
- Feed-forward with the weighted mean (6.25 %) gives a lower valve position than with 10 %,
  and the estimate at that position with the same mean gives the planned heat back.

## Why it matters
Valves differ: at the same 10 % one radiator is cold, another lukewarm. Without the thermostat's
own opening point the lukewarm radiator shows 0 W and its heat is missing in the house balance.
