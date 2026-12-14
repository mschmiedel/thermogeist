# SCN-HEAT-018: Each thermostat shows its own minimum opening

**Spec:** CTL-026, CTL-024
**Test:** `tests/ha/test_thermostats.py::test_thermostat_shows_its_minimum_opening`

## Initial state
A heat-pump house with a living room and a Sonoff TRVZB (valve-based), no opening point entered.

## Steps
1. Read the thermostat's *Minimum opening* sensor.
2. Set *minimum opening above opening point* on the house to 0 %.
3. Enter *valve opens from* 7 % for the thermostat.

## Expected result
- 20 %, `opening_point_pct` 10, `opening_point_source` `default`, `above_opening_point_pct`
  10, `closes_fully` false, `source` `house_value`.
- With 0 %: 10 %, `closes_fully` true.
- With 7 %: 7 %, `opening_point_source` `entered`.

## Why it matters
The minimum belongs to the valve: two radiators in one room can have different values, and the
user needs to see which one applies without working it out.
