# SCN-LRN-005: Steady hours away from the target count, closed valves do not

**Spec:** LRN-030, LRN-031, LRN-039
**Test:** `tests/core/test_learning.py::test_wider_band_and_open_valves_only`

## Initial state
A room with target 21.5 °C; radiators give 150 W, the model expects 300 W. Every hour follows
a quiet hour.

## Steps
1. A steady hour at 20.7 °C (0.8 K below the target) with the valve open the whole hour.
2. A steady hour at 22.0 °C (0.5 K above) in which the radiators gave heat in only 5 of the
   60 minutes (valve at or below the opening point otherwise).
3. The same hour with heat in 6 of the 60 minutes.

## Expected result
1. Observation with ratio 0.5: the room is steady, so heat in equals heat out, even away from
   its target.
2. None: with the valve closed the estimate is 0 W, so the hour could only say "at most this
   much"; a leaking valve or a computer would push the factor down.
3. Observation: 10 % of the minutes with heat is enough.

## Why it matters
With the narrow band of ±0.3 K most rooms found almost no quiet hours, because they sat a
little above or below their target for days. Rooms held at 0 % by other heat must not teach
that they need nothing.
