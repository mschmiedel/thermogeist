# SCN-OVR-006: Automations change the base setpoint, people override

**Spec:** OVR-013, OVR-003, RUL-051
**Test:** `tests/ha/test_automations.py::test_automation_changes_the_base`

## Initial state
A room with base setpoint 20 °C. One automation sets the room's climate entity to 21 °C, another
one sets it to 22 °C through a script.

## Steps
1. Trigger the first automation twice in central mode auto.
2. Start a holiday (setback 4 K) and trigger the first automation.
3. Trigger the second automation.
4. Set 19 °C without an automation and without a user, as a voice satellite does.
5. Trigger the second automation again (same value).
6. Trigger the first automation (another value).

## Expected result
- 1: base and target 21 °C, reason `setpoint`, no override; one logbook entry with the name of the
  automation, not two.
- 2: target stays 17 °C, reason `holiday`.
- 3: base 22 °C, target 18 °C, reason `holiday`.
- 4: override 19 °C, reason `manual_override`, base still 22 °C.
- 5: the override stays.
- 6: base 21 °C, the override ends, target 17 °C.

## Why it matters
Seen in a real house: an hourly caller set five rooms back to 21 °C at the next full hour, each
time the holiday was started again.
