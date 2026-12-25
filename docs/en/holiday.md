# Holiday

**English** | [Deutsch](../de/holiday.md)

Away for several days? Set the house to *Holiday*. The rooms cool down a few degrees, and
Thermogeist heats them up again in time so the house is warm when you come back.

## Why only for several days

A house cools down slowly. In a working day a well-insulated house loses only a few tenths of a
degree, so lowering the temperature for a few hours saves almost nothing – with a heat pump,
heating up again quickly can even cost more. Over several days the house really cools down, and
every degree less saves roughly 5–6 % of the heating energy for that time.

## How to use it

1. On the house device, set **Holiday until** to the day and time you come back (optional).
2. Set **Central mode** to *Holiday*.

The logbook of the house then says what happens, e.g. *holiday until 2027-01-05 00:00: rooms
4 K lower, not below 15 °C; heating up from 2027-01-04 00:00*.

That is all. Without an end date, the holiday lasts until you set the central mode back to
*Auto*. If *Holiday until* lies in the past when you choose *Holiday*, it is ignored and
cleared. **Holiday: no end date** clears it at any time.

## What the rooms do

Each room aims for its base setpoint minus the **holiday setback** (4 K), but not below the
**holiday floor** (15 °C), and never above its own base setpoint:

| Room | Setpoint | During the holiday |
|---|---|---|
| Bathroom | 22 °C | 18 °C |
| Living room | 21 °C | 17 °C |
| Bedroom | 17 °C | 15 °C (floor) |
| Store room | 12 °C | 12 °C (its own setpoint) |

Prefer the same temperature everywhere? Set **Holiday type** to *Set to*: every room then aims
for the **holiday temperature** (16 °C), again not below the floor and never above its own base
setpoint – a store room at 12 °C stays at 12 °C.

The [temperature correction](rooms.md#correcting-all-rooms-at-once) of the house (e.g. from your
weather automation) does not act while the holiday target applies: the holiday alone decides. It
acts again from the start of heating up.

The floor keeps cool rooms dry: below about 15 °C, cold outer walls get damp and mould can grow.
Frost protection (7 °C) only protects against frost.

An open window still closes the valve. Your thermostats show the holiday target on their
display, and the room's climate entity in Home Assistant shows it too. Its attribute
`base_setpoint` shows the base setpoint that applies again after the holiday, `active_reason`
why the target is what it is, and `target_explained` how it came about,
e.g. `21 → holiday -4 K = 17 → floor ≥ 15 = 17 → own_setpoint ≤ 21 = 17`: each step names its
source (`holiday`, `floor`, `own_setpoint`, `manual` = [override](rooms.md#overrides)) and the
result after it.

## Coming back

**Holiday heat-up time** before the end, the rooms aim for their setpoints again: 24 h for a
heat pump (it heats up slowly at a low flow temperature, which is efficient), 8 h for a boiler,
4 h for direct electric heating. The sensor **Heating up from** shows when that starts. At the
end, the central mode goes back to *Auto* by itself and the logbook says so – also if Home
Assistant was off at that moment.

## Lower the heat pump, too

Thermogeist only controls the rooms; it never writes to your heat pump or boiler. If only the
rooms are lowered, the heat generator keeps its full flow temperature: the valves throttle,
little heat is taken, and a heat pump switches on and off all the time.

So lower the heating curve as well. The house has the binary sensor **Holiday setback active**
for this: on while the holiday target applies, off as soon as heating up starts – not only at
the end, so your heat pump has its full flow temperature again while the rooms heat up.
Attributes: `setback_k`, `until`, `preheat_from`.

Example for a Panasonic Aquarea with HeishaMon, whose zone offset shifts the flow temperature
(adapt both entity ids and your normal offset; here it is +1 K):

```yaml
automation:
  - alias: "Heat pump: holiday setback"
    triggers:
      - trigger: state
        entity_id: binary_sensor.home_holiday_setback_active
    actions:
      - action: number.set_value
        target:
          entity_id: number.heishamon_zone_1_offset
        data:
          value: "{{ -3 if trigger.to_state.state == 'on' else 1 }}"
```

How much lower? −4 K on the flow is a careful start. A house whose rooms go from 21 to 17 °C
needs roughly 5–7 K less flow at 0 °C outside. If the heat pump still cycles a lot, go further
down; if rooms fall below their holiday target, go less far.

## Turning a thermostat during the holiday

Someone looks after the house or you come back early and turn a thermostat – or set the room in
Home Assistant? Display and climate entity both show the holiday target, and what you set is an
[override](rooms.md#overrides): turn to 19 °C and the room heats to 19 °C, turn to 10 °C and it
stays at 10 °C. The base setpoint does not change. The override ends when heating up starts;
from then on the base setpoint applies again. The logbook notes both.

To change what applies **after** the holiday, change the room's **base setpoint**.

## Automations during the holiday

While the holiday target applies, **automations cannot override it through the room's climate entity**.
Otherwise an automation that sets temperatures every hour, for example from the weather, would
end the setback at the next full hour without you noticing.

| Who sets the temperature | While the holiday target applies | From the start of heating up, and outside the holiday |
|---|---|---|
| You, in the app or on a dashboard | applies (override) | applies (override) |
| Voice assistant | applies (override) | applies (override) |
| Someone turns a thermostat controlled by valve | applies (override) | applies (override) |
| An automation, also through a script | **ignored** | applies (override) |
| A wall button that works through an automation | **ignored** | applies (override) |
| An automation that sets the **thermostat's own** climate entity (valve control) instead of the room's | applies – looks like a turned knob | applies (override) |
| Node-RED, AppDaemon and other tools of their own | applies – not recognised as an automation | applies (override) |

**How you notice:** the logbook of the room says, for example, *automation "Weather" wanted 21 °C;
ignored, because the holiday target applies* – once per room and automation during a holiday, not
every hour. The active reason stays *Holiday*.

**What automations can still do:**

- Change the **base setpoint**. During the holiday it moves the target of the room as well: with
  *Lower by* 4 K, a base setpoint of 22 °C instead of 21 °C means 18 °C instead of 17 °C. It also
  ends an override of the room.
- Change the **temperature correction**. It does not act during the holiday target, but it does as
  soon as heating up starts.
- Change the **central mode**, for example to end the holiday.

**What to do**

- Automation that sets temperatures: let it write the
  [base setpoint or the temperature correction](rooms.md#overrides) instead.
- Node-RED, AppDaemon: pause the flow while **Holiday setback active** is on.
- A room is warm although the holiday is on? Look at its active reason. If it says *Set by hand*,
  press **End override**.

## Settings

All on the house device under *Configuration*, like the other control settings:

| Setting | Default | Range |
|---|---|---|
| Holiday type | *Lower by* | *Lower by* (the setback) or *Set to* (the holiday temperature) |
| Holiday setback | 4 K | 0–8 K |
| Holiday temperature | 16 °C | 7–20 °C |
| Holiday floor | 15 °C | 7–20 °C |
| Holiday heat-up time | heat pump 24 h, boiler 8 h, electric 4 h | 0–72 h |

If the house is not warm enough on arrival, increase the heat-up time.
