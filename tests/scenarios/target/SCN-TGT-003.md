# SCN-TGT-003: Room entities show the chain

**Spec:** RUL-061
**Test:** `tests/ha/test_holiday.py::test_rooms_show_the_target_chain`

## Initial state
A room with setpoint 20 °C.

## Steps
1. Central mode auto.
2. Central mode holiday.
3. Central mode stop.

## Expected result
- 1: climate attribute `target_explained` is `20`.
- 2: `20 → holiday -4 K = 16 → floor ≥ 15 = 16 → own_setpoint ≤ 20 = 16` on the climate entity and
  the active reason; `target_chain` has three steps, the first changed the value.
- 3: reason `central_stop`; the chain `20` is still shown (the holiday is no longer active), so
  it is clear what applies once heating runs again.

## Why it matters
The dashboard shows how the target came about, not only the number.
