# SCN-HEAT-015: Each valve gets the room position on its own opening point, closed below it

**Spec:** CTL-024, CTL-025, CTL-026
**Test:** `tests/core/test_valve.py::test_position_per_thermostat_and_dead_zone`

## Initial state
A room with two valves: opening point 7 % and 10 %; room opening point 8.5 % (mean).

## Steps
1. Translate room positions 8.5 %, 30 %, 100 % and 0 % to each valve.
2. Dead zone for a valve with opening point 10 %: positions 10 %, 11 %, 12 %, 15 %, starting
   closed and starting open.
3. Minimum opening for distance 10 % and 0 % at opening points 7 % and 10 %.

## Expected result
- 8.5 % gives each valve its own opening point; 100 % stays 100 %; 0 % stays 0 %; 30 % gives
  the earlier-opening valve a little less than the other.
- Closed valve: 10 % and 11 % stay 0 %, 12 % and 15 % open to that position. Open valve:
  11 % stays 11 %, 10 % closes to 0 %.
- Minimum: 17 % and 20 % with distance 10 %; 7 % and 10 % with distance 0 % (closed by the
  dead zone).

## Why it matters
Positions below the opening point move the motor without moving water. Closing fully saves motor
runs and seals the valve; the reopening margin keeps a plan hovering at the opening point from
switching the valve on and off.
