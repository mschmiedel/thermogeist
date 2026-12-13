# SCN-HEAT-011: Half the water still gives most of the heat

**Spec:** CTL-036
**Test:** `tests/core/test_valve.py::test_half_the_water_still_gives_most_of_the_heat`

## Initial state
A heat-pump circuit as measured in the field: flow 36.9 °C, room 20 °C, 4.6 K spread at full flow.

## Steps
1. Compute the share of the full output at 0 %, 10 % … 100 % of the flow.
2. Flow below the room temperature.

## Expected result
- Half the flow gives about 84 % of the output; no flow gives 0, full flow 100 %.
- The output rises with the flow and is always a larger share than the flow itself.
- Flow below the room: 0.

## Why it matters
With less water, the water cools down more inside the radiator and gives off more heat per
litre. Ignoring this made Thermogeist estimate half the heat the heat pump measured.
