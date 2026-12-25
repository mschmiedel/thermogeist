# Set by hand

**English** | [Deutsch](../../de/faq/manual_override.md)

## What you see

Active reason: **Set by hand**

## What it means

Someone set this room's temperature by hand: on the room's climate entity, by voice (`source`
`ha`), or by turning a thermostat (`source` `device`). The room aims for exactly this value
(`value`) until the next change: until its base setpoint changes or the plan changes, for
example when the house temperature correction changes, a holiday starts or heating up before its end begins. If that time is known in
advance, it is shown as `until` ([details](../rooms.md#overrides)).

## What to check

1. The logbook: who set it, and when.
2. The room's **Base setpoint**: what applies after the override.

## What to do

- Want back to the plan now? Press **End override** on the room, or set the climate entity to
  the planned value.
- Want the value for good? Set it as the room's **Base setpoint** instead.
- An automation keeps setting overrides? Let it write the **Base setpoint** instead of the
  climate entity. During the holiday target its values are ignored
  ([details](../holiday.md#automations-during-the-holiday)).
