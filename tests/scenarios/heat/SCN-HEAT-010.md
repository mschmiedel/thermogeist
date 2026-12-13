# SCN-HEAT-010: The water flow follows the house setting for quick valves

**Spec:** CTL-036, CTL-014
**Test:** `tests/core/test_valve.py::test_flow_follows_the_house_setting`

## Initial state
The valve characteristic with the default setting (30 % flow at 20 % valve) and with 12 % and 50 %.

## Steps
1. Compute the share of the full flow at 10 %, 20 % and 100 % valve.
2. Compute the valve position back from the flow.

## Expected result
- 10 %: no flow (opening point). 20 %: exactly the setting (30 %, or 50 % when set so). 100 %: full flow.
- A higher setting gives more flow at the same position.
- Going back from the flow gives the same valve position.

## Why it matters
Valve inserts release much of the flow in the first millimetres of lift. How much differs from
valve to valve, so one value on the house describes it, and both directions must agree.
