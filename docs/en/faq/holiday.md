# Holiday

**English** | [Deutsch](../../de/faq/holiday.md)

## What you see

Active reason: **Holiday**

## What it means

The central mode of the house is set to *Holiday*. With holiday type *Lower by* (`kind` shift)
the room aims for its base setpoint minus the holiday setback (`setback_k`); with *Set to*
(`kind` set) for the holiday temperature (`target_c`). Never below the holiday floor
(`floor_c`), never above its own base setpoint. `until` shows when the holiday ends. A house
temperature correction does not act now; `correction_ignored_k` shows it ([details](../holiday.md)).
If someone turns a thermostat, the reason becomes *Set by hand* ([FAQ](manual_override.md)).

## What to check

1. **Central mode** and **Holiday until** on the house device.
2. **Heating up from** shows when the rooms start heating up again.

## What to do

- A room does not follow your automation? During the holiday it changes the base setpoint, and
  the room stays lowered from there ([details](../holiday.md#automations-during-the-holiday)).
- Back early? Set the central mode to *Auto*.
- Not warm enough on arrival? Increase **Holiday heat-up time** on the house device.
