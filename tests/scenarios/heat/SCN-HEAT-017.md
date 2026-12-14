# SCN-HEAT-017: Minimum opening from the opening point, written per thermostat

**Spec:** CTL-026, CTL-025, CTL-024, ACT-041
**Test:** `tests/ha/test_control.py::test_minimum_follows_the_opening_point`

## Initial state
A heat-pump house, a controlled living room with a Sonoff TRVZB, room at its target.

## Steps
1. Set *minimum opening above the opening point* to 0 % and let the plan settle at the minimum.
2. Set it back to 10 %.
3. Load a stored house whose override was saved under the former, absolute meaning (25 %).

## Expected result
- With 0 % the room plans 10 % (its opening point) and the valve gets 0 %, the device fallback
  (closing degree) 100 % (= 0 % open).
- With 10 % the valve gets 20 %.
- The stored 25 % becomes 15 % above the opening point.

## Why it matters
"Minimum opening" should mean the same flow for every valve; 0 % must close the valve instead of
leaving it at a position that does nothing.
