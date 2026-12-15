# Thermostats

**English** | [Deutsch](../de/thermostats.md)

> **Observe first, then control.** New rooms start in observe mode: Thermogeist only shows
> what it would do. When you are happy with the plan, switch **Control** on for the room.

## Add a thermostat

Thermostats belong to their room. When you **add a room**, Thermogeist asks at the end:
**Add a thermostat** or **Done** – add all of the room's thermostats right there. Later: open the
Thermogeist entry of your house, click the gear icon (⚙) next to the room and choose **Add
thermostat**. A room can have several thermostats.

The room is saved as soon as its own steps are done, and every thermostat as soon as its last
step is confirmed. If a value is not at hand, simply close the dialog: only the device you are
entering is lost. Continue later from the room's gear icon.

The same menu offers **Edit room**, **Edit thermostat** and **Remove thermostat**. To move a
thermostat to another room, remove it here and add it there; on removal it gets its own device
settings back.

```mermaid
flowchart TD
    N["While adding a room:<br/>Add a thermostat?"] --> A
    G["Later: ⚙ next to the room →<br/>Add / Edit thermostat"] --> A
    A["Step 1: thermostat device,<br/>radiator rated output"] --> B{"Known to Thermogeist?<br/>(profile or Zigbee2MQTT)"}
    B -- "yes" --> C["Step 2: How to control<br/>▸ Detected roles ▸ More"]
    B -- "no" --> D["Step 2: How to control,<br/>roles to choose ▸ More"]
    C --> E["Saved – the room observes"]
    D --> E
    E --> F["Switch Control on: device settings are set,<br/>the plan is written every minute"]

    P1["Radiator data sheet or size and type"] -.-> A

    classDef step fill:#cfe3ff,stroke:#3b78c4,color:#000
    classDef ask fill:#e6e6e6,stroke:#777,color:#000
    classDef prep fill:#fff1b8,stroke:#c9a200,color:#000,stroke-dasharray: 4 3
    class N,G,A,C,D,E,F step
    class B ask
    class P1 prep
```

### Step 1: device

| Field | What to enter |
|---|---|
| Thermostat | The thermostat device in Home Assistant (it must have a climate entity). |
| Radiator rated output | Optional. The radiator's output in W at 75/65/20 °C, from its data sheet or type plate. |
| Valve opens from | Optional, 0–20 %. The valve position below which no water flows; empty means 10 %. Lower it if the radiator is still lukewarm at 10 %. It also sets this valve's minimum opening ([details](#opening-point-minimum-opening-and-closing)). |

### Step 2: what does what?

Thermogeist recognises known models and pre-fills which entity does what. Then only **How to
control** is shown open; the detected entities sit in the collapsed section *Detected roles –
check if you like*, calibration and valve confirmation under *More*. For a thermostat
Thermogeist does not know, the roles are shown open. Change anything that looks wrong; empty
fields are simply not used. You can pick entities of
other devices too – some integrations (e.g. Bosch Smart Home) split climate and valve
position across separate devices.

To change a thermostat later: gear icon (⚙) next to its room → **Edit thermostat**.

| Role | Meaning |
|---|---|
| Climate entity | Required. The thermostat's own climate entity. |
| Valve position (read) | Only if the thermostat reports how far its valve really is open. Leave it empty for the Sonoff thermostats – Thermogeist works their position out itself (see below). Never choose the entity from *Valve position (set)*: it only echoes what Thermogeist wrote (the dialog refuses it; the Bosch BTH-RA is the exception the profile fills in itself). |
| Valve position (set) | Lets Thermogeist set the valve directly. Without it, the thermostat is controlled by its setpoint. |
| Minimum opening on the device | A fallback stored on the thermostat; it still works if Home Assistant is down. |
| External temperature input | Lets the thermostat use your room sensor instead of its own. |

Known models today:

| Model | Kind | Notes |
|---|---|---|
| Sonoff TRVZB | Valve-based | Firmware 1.3.0 or newer (older firmware raises a [warning](faq/thermostat_firmware_old.md)). Thermogeist switches off *smart temperature control*, uses your room sensor and sets *temperature accuracy* to −0.2 K, so the thermostat opens as soon as the room is a little below its setpoint (factory: 1 K). |
| Sonoff TRV-ZBT (Gen2) | Valve-based | Switch off *smart temperature control*. |
| Bosch Radiator Thermostat II (BTH-RA) | Valve-based | No minimum opening on the device. Keeps a written valve position for 15 minutes only; Thermogeist confirms it every 10 minutes. |

**Other thermostats via Zigbee2MQTT:** if Home Assistant's MQTT integration is set up,
Thermogeist reads what Zigbee2MQTT knows about the device and fills in the roles from the usual
names (valve position, minimum opening, external temperature, child lock). The dialog then
shows *Detected from Zigbee2MQTT (not tested)*. Check the suggestions; Thermogeist changes no
device settings on such thermostats, because it does not know what they would switch off.
Without MQTT, or if nothing fits, the thermostat is controlled by its setpoint.

Every other thermostat works **setpoint-based**: Thermogeist tells it which temperature to aim
for, and the thermostat moves its valve itself.

### How to control

In the second step you choose **How to control**:

| Choice | What happens |
|---|---|
| Automatic (default) | By valve position if *Valve position (set)* is filled in, otherwise by setpoint. |
| By valve position | Thermogeist sets the valve itself: calm, with minimum opening and feed-forward. Needs *Valve position (set)*. |
| By setpoint | The thermostat regulates with its own controller; Thermogeist only sends the right target. Works with every thermostat, also with valve-based ones if you prefer it. |

**By setpoint, with external temperature input** (e.g. Bosch): Thermogeist sends the room
temperature to the thermostat and sets the room target as its setpoint. The thermostat then
regulates on the real room temperature.

**By setpoint, without external temperature input:** the thermostat measures next to the warm
radiator and would stop heating too early. Thermogeist compares its reading with the room sensor
(30-minute average) and adds the difference: room target 20 °C, thermostat 2.5 K warmer than the
room → setpoint 22.5 °C. The thermostat display therefore shows the corrected value. Setpoints
stay within 5–30 °C in 0.5 K steps.

Limits of *by setpoint*: no minimum opening and no calm valve movement – the thermostat's own
controller decides how far it opens.

> **Limit of control by setpoint: everything on the thermostat's display is ignored.**
> Turning the knob or pressing buttons on the thermostat does nothing lasting – Thermogeist puts
> its own value back within about a minute. Set the temperature in Home Assistant (the room's
> climate entity, dashboards, voice assistants). The reason: Thermogeist only sees the setpoint
> on the thermostat, not who changed it. A person at the knob, the thermostat's own schedule,
> its window function or its frost protection all look the same.
>
> Further limits: without an external temperature input the display shows a corrected value
> instead of your room setpoint, and the thermostat's own controller decides how far the valve
> opens. Rooms can therefore end up half a degree too warm. If your thermostat offers a valve
> position, control by valve is the calmer choice. Switch off the thermostat's own schedules
> and window detection.
>
> Some thermostats report their valve position only every now and then. Bosch Smart Home
> radiator thermostats, for example, often report it minutes to hours after the valve has
> moved – you can already feel the heat while the position still says 0 %. The control is not
> affected (it works with the setpoint), but the *Estimated radiator output*, the *Radiator
> size* and the *Valve position* of such rooms are only rough.

## Control

Each room has a switch **Control**. Off (default): observe only. On: Thermogeist writes to the
room's thermostats – the valve position or the setpoint, depending on *How to control*.

What happens when you switch it on:

1. For 90 seconds after a Home Assistant restart nothing is written (*Waiting after restart*).
2. Device settings needed for control are applied – e.g. Bosch `operating_mode` → *manual*,
   Sonoff *smart temperature control* off. The previous values are remembered. These settings
   are checked every minute: if the thermostat resets one itself – a firmware update often
   does, e.g. the Sonoff falls back to its own sensor – Thermogeist sets it again at once,
   sends the room temperature again and notes it in the logbook.
3. Every minute, by valve position: planned valve position, minimum opening (Sonoff), room
   temperature as external temperature, and the room target as the thermostat's setpoint, so its
   display stays honest.
4. By setpoint: room temperature as external temperature (if possible) and the setpoint – changes
   of at least 0.5 K, at most every 10 minutes. Window open or *Stop*: 5 °C at once.

What happens when you switch it off: all remembered device settings and the valve position are
put back; setpoint thermostats get the plain room setpoint. The thermostat regulates on its own
again.

**New or replaced thermostat:** when the thermostats of a room change – added, replaced, removed or edited – the room's control starts fresh from the heat demand. What it learned belongs to the old valves. This happens on its own.

**Turning the knob** on a thermostat controlled **by valve** sets an override until the next
change (after 20 seconds without further turning, see [Overrides](rooms.md#overrides)). You see
it in the logbook. On a thermostat controlled **by
setpoint** the knob is ignored (see the limit above).

**Window function of the thermostat:** some thermostats lower their setpoint themselves when a
window opens (to 8 °C, for example) and put it back on closing. That must not become your room
setpoint. So on a thermostat controlled by valve, while a window contact of the room is open
and for 2 minutes after closing, Thermogeist ignores setpoint changes on the thermostat and
afterwards writes its own value again. A knob turned in that time is ignored too – turn it again
later or set the room in Home Assistant. This works only if the window contact is also chosen in
the Thermogeist room.

**After the window:** once all contacts are closed (10 seconds by default), the valve goes
straight to the position needed now – no slow ramp-up, also with a heat pump. A room that is
still too warm goes back to its position from before the window at most, never higher. Thermostats
controlled by setpoint get 5 °C while the window is open; some (Bosch Smart Home) switch
themselves *off* at 5 °C. Thermogeist switches them back to *heat* and sends the setpoint
again. The same straight return happens after a silent room sensor reports again: until then
the valve stays at the safe minimum opening.

```mermaid
sequenceDiagram
    participant W as Window contact
    participant T as Thermogeist
    participant V as Thermostat
    W->>T: opens
    Note over T: 30 s – airing briefly changes nothing
    T->>V: close (valve 0 %, by setpoint 5 °C)
    W->>T: closes (also: tilted → closed → open)
    Note over T: 10 s – switching to tilted does not count
    T->>V: straight to the position needed now
    Note over V: switched off by itself? back to heat
```

**After a restart** of Home Assistant every room continues from its last planned position
and moves on from there as calmly as before – a restart never makes the valves jump.

```mermaid
sequenceDiagram
    participant HA as Home Assistant
    participant T as Thermogeist
    participant V as Thermostat
    HA->>T: start
    Note over T: last plan, correction and learned values come back
    Note over T: 90 s nothing is written (sensors start up)
    T->>V: check device settings, set again if reset
    T->>V: continue from the last planned position, calmly
```

**If a thermostat keeps changing its valve on its own**, Thermogeist writes again up to three
times per hour, then switches the room back to observe and shows a repair issue
([FAQ](faq/device_overrides_valve.md)).

Before you switch control on, retarget your own automations, dashboards and voice assistants
from the thermostat to the room's climate entity – otherwise two regulators fight.

### Opening point, minimum opening and closing

Three things decide how far a valve may close:

- **Opening point** (per thermostat, *Valve opens from*, usually 10 %): below this position no
  water flows. Feel the radiator: still lukewarm at 10 %? Then its valve opens earlier, enter
  e.g. 7 %. Still cold at 15 %? Enter a higher value.
- **Minimum opening above opening point** (on the house): how far above its opening point a
  valve stays at least. Heat pump: 10 %.
- **Closing fully:** between 0 % and the opening point no water flows, so Thermogeist uses no
  position in between. When a valve would go to its opening point or below, it gets **0 %** at
  once – one motor run instead of a step every few minutes, and the valve is pressed shut.
  It opens again only once the plan is at least 2 % above its opening point, and then goes
  straight there instead of crawling through positions without water.

Example, heat pump with 10 % minimum opening above opening point:

| Thermostat | Opening point | Minimum position | When the room is clearly too warm |
|---|---|---|---|
| typical valve | 10 % (empty) | 20 % | closes to 0 % |
| valve that opens early | 7 % | 17 % | closes to 0 % |

With several thermostats in one room Thermogeist plans one position for the room and gives each
valve the position at which it lets the same share of water through: a valve that opens earlier
gets a little less. Each thermostat shows its own value on the sensor *Minimum opening
thermostat*.

**Where the house value comes from:** the setting shows `source: profile` while it follows your
heating type (heat pump 10 %) and `source: user` once you changed it. A value you had set
before this setting counted from the opening point was converted once: old value − 10 %, so
10 % became 0 % and 25 % became 15 %. Press *Reset control settings to profile* on the house to
go back to the default.

**Which minimum opening do I need?** A heat pump needs water flowing through its circuit. If your
heat pump is separated from the radiators by a **parallel buffer tank** (or a hydraulic
separator), it gets that water from the buffer and the radiator valves do not matter for it:
**0 %** is right, and rooms may close. Without such a separation, or with a buffer in series in
the return, keep 5–10 %. If you are unsure, ask your heating installer or keep the default.

With 0 % a room that is warm enough rests at its opening point, which means closed: its radiator
is cold. A valve with an opening point that is too high (entered, or the 10 % default when it
really opens earlier) can still let a little water through at its "minimum": then lower its
opening point.

### When the room is too warm

Two settings on the house decide what happens when a room gets warmer than its target: the
**dead band** (heat pump: 0.5 K) and the **minimum opening above opening point** (heat pump:
10 %, you may have changed it). Example: target 19.5 °C, dead band 0.5 K, a valve with the usual
opening point of 10 % and 20 % minimum opening above it, so the valve stays at 30 % at least.

| Room | What Thermogeist does | Limits you may see |
|---|---|---|
| below 19.0 °C (more than the dead band too cold) | Regulates normally: feed-forward plus reaction to the difference. The valve may open, slowly, but **never closes further**, whatever the calculation says. | `hold_when_cold` |
| 19.0–19.5 °C (close to the target) | The valve may close a little early, so the room does not overshoot. | – |
| 19.5–20.0 °C (inside the dead band) | A little too warm, still fine. The quick reaction ignores it; the valve is not opened further and may close, but not below 30 %. | `hold_when_warm`, `min_opening` |
| 20.0–20.5 °C | As before, but now the quick reaction also pulls down. Still not below 30 %. | `hold_when_warm`, `min_opening` |
| above 20.5 °C (dead band + 0.5 K) | **Comfort comes first:** the minimum opening no longer applies. The valve may close below 30 %, slowly, towards what the calculation says; once it reaches its opening point it closes fully. | `min_opening_relaxed` |
| back at 19.5 °C (the target) | Only now does the minimum opening apply again – at once, not slowly. In between the previous state stays, so it does not switch on and off with every tenth of a degree. | `min_opening` |

**A hard rule in both directions:** a room that is too warm never gets more heat, a room that
is clearly too cold never gets less – even when a warmer afternoon or a higher flow temperature
make the calculation expect less demand. Only close to the target may the valve close early.

**Why:** a heat pump works most efficiently when water flows through every radiator. Thermogeist
therefore accepts half a degree too much rather than closing a valve. Only when it gets
noticeably too warm does comfort win. A room that often shows `min_opening_relaxed` has a
radiator that is too big for it at the minimum opening.

Sonoff thermostats rest on their stored minimum opening (*closing degree*, the thermostat's own
minimum position from above) while the room is warmer than its setpoint. Whenever the planned position is below the minimum opening,
Thermogeist lowers that stored value along with it, and puts it back to the minimum opening once
the plan is there again. Sun or a gaming PC therefore no longer keep the valve at the minimum.
It changes this value only together with the valve position, at most every 10 minutes and in
steps of at least 3 %: every change moves the motor and costs battery.

**A room that stays too warm teaches the control.** While a room is above its target, the slow
correction keeps lowering the planned position, even when the room is far above it. A lasting
overshoot means the calculation asks for too much – because of sun, devices or a heat demand
that is set too high – and the room should not have to swing back first before that is learned.

With a boiler the dead band is 0.2 K and the minimum opening 0 % above the opening point, so this
stage practically never applies: valves may close fully at any time.

## Child lock

Rooms whose thermostats have a child lock get a switch **Child lock** and a button
**Child lock: off for 30 min**. They work whether the room is observed or controlled.

| What happens | What Thermogeist does |
|---|---|
| You switch *Child lock* on | All thermostats of the room are locked and stay locked. |
| Someone locks a thermostat at the device or in Zigbee2MQTT | Taken over: the switch goes on, the other thermostats of the room follow. |
| The lock of a thermostat goes off while the switch is on | It is switched on again, with a logbook entry. |
| You press *off for 30 min* | The lock goes off and the switch shows off; *Child lock back on* shows "in 30 minutes" and the logbook says until when. Afterwards the lock and the switch go on again by itself, also after a restart. Switching *Child lock* on or locking a thermostat in between ends the time early. |
| You switch *Child lock* off | All thermostats of the room are unlocked. |

**Why does unlocking at the device not count?** Thermogeist cannot tell a person who unlocks the
device from a firmware update or battery change that resets the lock – and protecting against
exactly that is the point of the switch. To unlock for good, switch it off in Home Assistant; for
a battery change, use the button.

When you add a thermostat whose lock is already on, the switch starts on: Thermogeist never
switches a lock off on its own.

## Flow temperature (optional)

On the house (**Configure**) you can choose a **flow temperature sensor** – the temperature of
the water going to the radiators, e.g. from your heat pump. Together with the radiator outputs
and the house heat load, Thermogeist then calculates a good starting valve position instead of
finding it slowly.

Optionally also a **return temperature sensor** – the water coming back, measured at the same
place (e.g. heating circuit return). Without it Thermogeist assumes the radiators are 2.5 K
cooler than the flow on average (5 K spread). With it the measured spread is used (30-minute
average, limited to 1–10 K). With a large spread the radiators are cooler, and the valves open a
bit further. The house return mixes all radiators, so it tells the average, not one radiator.
Calibrate strap-on return sensors the same way as the flow sensor.

### Heating curve instead of a sensor

No flow sensor? Answer **No, but I know the heating curve** and enter two points of the heating
curve set on your heat pump or boiler – you find it in its menu or app, often as a chart. For
example: at −10 °C outside the flow is 45 °C, at 15 °C outside it is 30 °C. Thermogeist draws a
straight line between the two points; colder than the cold point it stays at 45 °C, warmer than
the warm point at 30 °C – like the heating itself. Together with the outdoor temperature this
gives the flow temperature for the starting valve position and for the radiator size check.

A curve is the setting, not a measurement: hot-water charging, defrosting or a heat pump that
cannot reach the curve are not visible. A real sensor is better, the curve is much better than
nothing. With a curve there is no return sensor, so the spread stays at the assumed 5 K.

## Choosing the flow temperature sensor

The flow temperature is the most sensitive input of the feed-forward. At heat-pump temperatures
there are only a few kelvin between water and room, so **1 K measurement error changes the
calculated radiator output by 20–30 %**. Choose and check the sensor carefully.

**Where to measure**

| Sensor | Suitable? | Why |
|---|---|---|
| Heating circuit flow, after the buffer tank (where the radiators get their water) | **yes – recommended** | Shows what the radiators really get. During hot-water charging it drops slowly; Thermogeist then opens the valves a little – the right compensation. |
| Heat pump's own flow sensor (outlet of the heat pump) | **only with care** | During hot-water charging it shows 45–50 °C. Thermogeist would think the radiators are hot and close the valves, although they get cooler. With a buffer tank the heat pump's flow is also not what reaches the radiators. |
| Boiler flow without buffer | yes | Same water as the radiators. |

If you have no heating-circuit sensor and must use the heat pump's sensor: watch the planned
valve position during hot-water charging. A future version can hold the value during hot water
and defrost if you give it the heat pump's operating mode.

**Strap-on sensors: calibrate them**

Sensors strapped onto the pipe – even under insulation – often read **2–4 K too low**, because
they also feel the cooler surroundings. To find the offset without dismantling anything:

1. Wait for a time when the heat pump stands still (no heating, no hot water, no defrost) while
   the heating circuit pump keeps running – at night or on a mild afternoon, 30–60 minutes.
2. Then water in the buffer, the heat pump and the heating circuit flow has almost the same
   temperature. Compare your sensor with the heat pump's or the buffer's sensor.
3. Enter the difference as an offset for your sensor in Home Assistant.

Example from a real installation: heat pump flow 28.9 °C, heat pump return 28.2 °C, buffer
28.5 °C, heating-circuit strap-on sensor 25.6 °C → offset about +3 K.

**No sensor at all?** Thermogeist still works: without the feed-forward it finds the right valve
position through slow correction, which takes about a day instead of hours. The planned valve
position then shows `feed_forward_missing: flow_temperature`.

## What you see

On each room:

| Entity | Meaning |
|---|---|
| Planned valve position | What Thermogeist would set right now. Attributes show the parts: *feed_forward* (from the heat demand), *proportional* (reaction to the temperature difference), *integral* (slow correction), and *limits* that applied. If *feed_forward* is empty, *feed_forward_missing* tells you what is missing – usually the flow temperature sensor on the house or the radiator output. |
| Valve position *thermostat* | The actual valve position. Put it next to the planned one in a history graph. Attribute `source`: `reported` (the thermostat reports it) or `derived` (Sonoff: the thermostat moves between two positions with its own controller – the position Thermogeist set while it heats, the minimum opening while it rests; `hvac_action` shows which). |
| Minimum opening *thermostat* | This valve's own minimum: its opening point plus the house setting; `closes_fully` shows whether it closes fully when warm enough ([opening point, minimum opening and closing](#opening-point-minimum-opening-and-closing)). |
| Kind *thermostat* | Valve-based or setpoint-based, with *strategy* (your choice), profile and roles as attributes. |

### Planned and actual valve position

The *planned valve position* (on the room) is what Thermogeist wants. The thermostat's *valve
position* is what the device reports. Put both in one history graph. They are rarely exactly the
same, and usually that is fine:

| What you see | Why | Worry? |
|---|---|---|
| Completely different, *Control* is off | In observe mode Thermogeist writes nothing; the thermostat controls itself. | No |
| The actual one follows a few minutes later | Many thermostats report their position only every few minutes. | No |
| Small steps are missing, the actual one lags up to 3 % behind | Thermogeist bundles small changes to spare motor and battery: it writes again from a 3 % difference, at most every 10 minutes (from 1 % after 30 minutes). | No |
| Sonoff: the actual one jumps between the planned one and a lower value (saw-tooth) | The Sonoff switches between two positions by itself: the planned one while it heats, and its rest position (usually the minimum opening) once the room reaches its setpoint. The attribute `hvac_action` shows which applies. | No, that is how the device works |
| After a battery change or firmware update the valve opens and closes fully once | The thermostat calibrates itself. | No, if it follows again afterwards |

**When to take a look:**

- **The thermostat moves the valve itself.** If the reported position stays more than 5 % away
  from the written one for over 5 minutes, Thermogeist writes again – at most three times an hour.
  If that is not enough, the room switches back to observe mode and an issue appears under
  *Settings → Repairs* ([FAQ](faq/device_overrides_valve.md)). The attributes `rewrites_last_hour`
  and `last_confirmation` on the thermostat's kind entity show how often this happens and when the
  device last confirmed.
- **The position is right, but the room does not get warm**, although the flow is warm and no
  window is open: the valve does not open mechanically. Often the thermostat lost its calibration
  (e.g. after a firmware update) or the valve pin is stuck. Take the thermostat off, free the pin,
  calibrate again. When the thermostat itself reports the lost calibration (Sonoff TRVZB, Bosch
  Radiator Thermostat II), Thermogeist shows a repair issue
  ([FAQ](faq/thermostat_not_calibrated.md)); a stuck pin it does not detect yet.
- **A Sonoff stays in its rest position although the room is too cold:** the Sonoff thinks the
  room is warm enough, usually because it uses its own sensor instead of the room sensor.
  Thermogeist sets this setting again every minute when the device resets it. If that does not
  help, check in Zigbee2MQTT that the Sonoff is reachable.

### Limits you may see

| Limit | Meaning |
|---|---|
| `min_opening` | The valve stays at its minimum opening: its opening point plus the house setting (heat pump: 10 % above, so 20 % for a typical valve). With 0 % above, that is the opening point, and the valve is closed. |
| `min_opening_relaxed` | The room is more than the dead band + 0.5 K above its target, so the valve may close below the minimum opening ([when the room is too warm](#when-the-room-is-too-warm)). Typical for radiators that are too big for the room. |
| `hold_when_warm` | The room is above its target, so the valve is not opened further, whatever the calculation says. |
| `hold_when_cold` | The room is more than the dead band below its target, so the valve is not closed further, whatever the calculation says. |
| `rate_limit` | The valve moves slowly on purpose (heat pump: max. 10 % per 30 minutes). |
| `saturated` | The valve is fully open or at its lowest allowed position. |
| `stopped` | Central mode *Stop*: 0 %. |
| `safety` | The room sensor is silent: the valve goes to its minimum opening, at least 20 %. |

Each thermostat's *Kind* sensor shows what Thermogeist did with it: `last_write` and `last_write_value`, `last_confirmation`, `rewrites_last_hour` and `valve_refresh_minutes`. By setpoint: `last_write`, `last_write_value` (the setpoint sent) and `setpoint_offset` (the correction added to the room target).

The planned valve position also shows `flow_temperature_used`, `return_temperature_used` and `spread_used`.

**Values for “not calibrated”** (under *More*, next to *Calibration status*): what the calibration status shows when the thermostat lost its calibration, separated by commas, e.g. `0` or `error, ready_to_calibrate`. Pre-filled from the device profile (Sonoff TRVZB: `closing_steps` `0`); for other thermostats you can enter them yourself. Shown for 10 minutes, this raises a repair issue ([FAQ](faq/thermostat_not_calibrated.md)). Empty = no check.

**Confirm valve position every … minutes** (in the thermostat's settings): some thermostats drop a valve position set from outside after a while – the Bosch Radiator Thermostat II after 15 minutes. Thermogeist then resends the unchanged value at this interval (a radio message, no motor movement). Pre-filled from the device profile (Bosch: 10), empty = off.
