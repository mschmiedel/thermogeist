# SCN-CONTROL-018: The Sonoff's resting position is written as seldom as the valve

**Spec:** ACT-102, ACT-046
**Test:** `tests/ha/test_control.py::test_sonoff_rest_position_is_bundled_like_the_valve`

## Initial state
A controlled Sonoff TRVZB in a heat-pump house (minimum opening 40 %, closing degree 60 %),
target 20 °C.

## Steps
1. The room warms to 23 °C and stays there for 8 hours. The plan sinks below the minimum
   opening in small rate-limited steps.

## Expected result
1. The closing degree is never written more often than the opening degree, and two of its
   writes are at least 10 minutes apart.
2. Every closing degree written equals 100 minus the lower of the minimum opening (40 %) and
   the opening degree written last.

## Why it matters
Each closing degree write moves the motor. Following the plan, which changes by 1 % every few
minutes, ran the motor every 3 minutes and emptied the batteries of a thermostat in a week.
