# SCN-TGT-002: The chain as a readable line

**Spec:** RUL-061
**Test:** `tests/core/test_target.py::test_chain_explained`

## Initial state
Base 21 °C; holiday layers with 4 K and 15 °C; a second chain with a thermostat set to 19 °C.

## Steps
1. Explain the holiday chain.
2. Explain the chain with the manual value.
3. Explain a chain without layers.

## Expected result
- 1: `21 → holiday -4 K = 17 → floor ≥ 15 = 17 → own_setpoint ≤ 21 = 17`.
- 2: ends with `→ manual 19 = 19`.
- 3: `21`.

## Why it matters
One line answers "why does this room aim for 17 °C when I set 21 °C?".
