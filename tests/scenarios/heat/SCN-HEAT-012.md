# SCN-HEAT-012: Planning and estimate use the same valve curve

**Spec:** CTL-036, MDL-013, CTL-030
**Test:** `tests/core/test_valve.py::test_feed_forward_and_estimate_use_the_same_curve`

## Initial state
Flow 40 °C, room 20 °C, no return sensor (5 K spread assumed), default valve setting.

## Steps
1. Heat share at 10 % and 20 % valve; at 20 % with the setting 50 %.
2. For heat shares 20 %, 50 %, 80 %, 95 %: the valve position that gives it, then the heat share
   at that position.

## Expected result
- 10 %: 0. 20 %: about 70 %; with the setting 50 %: more than 80 %.
- Going there and back gives the same heat share; 0 % and 100 % map to 0 % and 100 % valve.

## Why it matters
The feed-forward plans the valve with the curve, the estimated output reads it backwards. If
they disagreed, the estimate would not match what the plan intended.
