# SCN-OVR-003: Setting the card is an override; the base stays

**Spec:** OVR-003, OVR-011, OVR-012
**Test:** `tests/ha/test_override.py::test_card_sets_an_override`

## Initial state
A room with base setpoint 20 °C, central mode auto.

## Steps
1. Set the room's climate entity to 22 °C.
2. Press *End override*.
3. Set 22 °C again, then set the climate entity to 20 °C (the planned value).

## Expected result
- 1: climate shows 22 °C with `override` 22 and `base_setpoint` 20; base setpoint entity 20;
  reason `manual_override` with `source` ha; logbook entry; *End override* available.
- 2: climate 20 °C, reason `setpoint`, logbook entry, *End override* unavailable.
- 3: the override ends again, with the logbook entry "set back to the planned value".

## Why it matters
A quick change never overwrites the base, and there are two easy ways back.
