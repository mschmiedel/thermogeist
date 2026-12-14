# Holiday

**English** | [Deutsch](../../de/faq/holiday.md)

## What you see

Active reason: **Holiday**

## What it means

The central mode of the house is set to *Holiday*. The room aims for its setpoint minus the
holiday setback (attribute `setback_k`), but not below the holiday floor (`floor_c`). `until`
shows when the holiday ends. If someone turned a thermostat of the room during the holiday,
`manual` shows the value: it applies until the holiday ends ([details](../holiday.md)).

## What to check

1. **Central mode** and **Holiday until** on the house device.
2. **Heating up from** shows when the rooms start heating up again.

## What to do

- Back early? Set the central mode to *Auto*.
- Not warm enough on arrival? Increase **Holiday heat-up time** on the house device.
