# SCN-TGT-004: The house correction shifts every room, within the setpoint range

**Spec:** RUL-060, RUL-062
**Test:** `tests/core/test_correction.py::test_correction_shifts_rooms`

## Initial state
Central mode auto, house correction −1 K.

## Steps
1. Decide for a room with base 21 °C.
2. Decide with correction 0 K.
3. Decide for a room with base 29 °C and correction +2 K, and one with 6 °C and −2 K.

## Expected result
- 1: reason `setpoint`, target 20 °C, parameter `correction_k` −1, chain `21 → correction -1 K = 20`.
- 2: target 21 °C, chain `21`, no `correction_k`.
- 3: 30 °C (`limits ≤ 30`) and 5 °C (`limits ≥ 5`).

## Why it matters
One number from a weather automation moves the whole house, and rooms keep their differences.
