# SCN-HOL-015: An automation does not end the holiday setback

**Spec:** RUL-063, RUL-055
**Test:** `tests/ha/test_holiday_automations.py::test_automation_ignored_during_holiday`

## Initial state
A room with base setpoint 20 °C. One automation sets its climate entity to 21 °C, a second one
does the same through a script.

## Steps
1. Trigger the first automation in central mode auto.
2. Start a holiday (setback 4 K).
3. Trigger the first automation twice, then the second one.
4. Set 19 °C without an automation and without a user, as a voice satellite does.
5. Trigger the first automation again.
6. Set the holiday end so that heating up runs, and trigger the first automation.

## Expected result
- 1: override 21 °C, as before.
- 3: the target stays 16 °C, reason `holiday`; one logbook entry per automation, with its name.
- 4: override 19 °C, reason `manual_override`.
- 5: the override of 19 °C stays.
- 6: override 21 °C: the holiday target no longer applies.

## Why it matters
Seen in a real house: an hourly caller set five rooms back to 21 °C at the next full
hour, each time the holiday was started again.
