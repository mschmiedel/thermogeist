# Controller

## Structure

```
Room model ──► Feed-forward ─┐
                             ├─► Heat demand 0–100 % ─► Limiters/overrides ─► Output shaping ─► Adapter
Actual temp ─► Feedback ─────┘
```

| ID | Block | Requirement | Status |
|---|---|---|---|
| CTL-001 | Feed-forward | Expected heat demand from the room model (MDL-013). Skipped without model data. | implemented |
| CTL-002 | Feedback | Slow PI controller on room temperature with anti-windup. The integral term is the learned correction. | implemented |
| CTL-003 | Limiters | Frost protection, over-temperature, sensor failure, window. Every intervention produces a reason code. | planned |
| CTL-004 | Output shaping | Minimum/maximum opening, dead band, rate limit, adaptation to the device's resolution. | implemented |
| CTL-005 | Controller speed | Integral time derived from the room time constant τ. | implemented |

## Profiles by heating type

| ID | Profile | Behaviour | Status |
|---|---|---|---|
| CTL-010 | Heat pump ("limiter") | minimum opening (default 20 %), dead band up to setpoint + 0.5 K, max. 10 % valve change per 30 min, setback max. 2 K with ramp | implemented |
| CTL-011 | Fossil ("comfort") | faster feedback, setback allowed, pre-heating with learned heat-up rate | planned |
| CTL-012 | Direct electric ("switching") | time-proportional cycling with long cycles | planned |

All profile values are defaults and can be overridden per house, group or room.

### Profile default values

Provisional until the controller is tuned with the simulator (M3). Shown on the house device so
users can see what their heating type implies.

| Parameter | Heat pump | Boiler | Direct electric | Why |
|---|---|---|---|---|
| Minimum valve opening | 20 % | 0 % | 0 % | Heat pumps need flow; boilers and electric heaters may close fully. 20 % already lets about 30 % of the water pass and gives about two thirds of the heat (CTL-036); 40 % gave nearly the full output, so rooms could not be throttled (simulator: 1.0 K overshoot in a living room, 1.6 K in a small bathroom) |
| Dead band above setpoint | 0.5 K | 0.2 K | 0.2 K | Heat pump: ignore small overshoots instead of closing |
| Max. valve change per 30 min | 10 % | 30 % | 100 % | Heat pump: slow and calm; electric: cycling needs full steps |
| Max. setback | 2 K | 4 K | 4 K | Heat pump: deep setbacks cost more to recover than they save |
| Valve flow at 20 % | 30 % | 30 % | 30 % | A property of the valves, not of the heat generator (CTL-036) |

| ID | Requirement | Status |
|---|---|---|
| CTL-013 | The profile for a heating type provides the default values above. | implemented |
| CTL-014 | The values above are editable on the house device (number entities, category configuration). A changed value overrides the profile until reset; attribute `source` shows `profile` or `user`. A button resets all of them to the profile. Changing the heating type keeps user values; untouched values follow the new profile. Allowed ranges: minimum opening 0–100 %, dead band 0–2 K, max. change 1–100 % per 30 min, max. setback 0–6 K, valve flow at 20 % 12–90 % (`MIN_FLOW_AT_REFERENCE_PCT`, `MAX_FLOW_AT_REFERENCE_PCT`: from a valve whose flow nearly follows its stroke to one that is nearly open after the first millimetre). | implemented |

## Controller details (M3)

Runs every minute per room, deterministic via `TimeProvider`.

| ID | Requirement | Status |
|---|---|---|
| CTL-030 | Feed-forward `u_ff = demand / available radiator output × 100 %` (MDL-011, MDL-012). The available output is computed at the **target** temperature, not the current room temperature: the feed-forward answers which position holds the room at its target. With the room temperature a room warmed by sun or devices looked like a radiator that can hardly give anything, and the feed-forward rose the warmer the room got (field finding PyM: 100 % at 22.8 °C with target 21.5 °C). Without heat load, radiator output or flow temperature it is 0 and feedback alone does the work. | implemented |
| CTL-031 | Proportional part `Kp × e` with `Kp = 15 %/K`. The error `e = target − room temperature`; overshoot inside the dead band counts as 0. | implemented |
| CTL-032 | Integral part with integral time `Ti = τ`, limited to 2–24 h; without heat load `Ti = 8 h`. It integrates the true error (the dead band only calms the proportional part). With a feed-forward it integrates upwards only while the room is at most 1 K below the target, so heating up after a setback does not wind it up; downwards (room above target) it always integrates, because a lasting overshoot means the feed-forward asks for too much (field finding PyM: 1.3 K too warm for hours with a frozen correction while the feed-forward said 100 %). Without a feed-forward it always integrates. Integration stops while the output is saturated (anti-windup). Start value: 20 % without feed-forward (`INTEGRAL_START_WITHOUT_FEED_FORWARD_PCT`: a typical valve already gives about two thirds of its heat there, CTL-036; 30 % overshot by 0.6 K in the simulator), 0 with; the start value is removed as soon as a feed-forward arrives (and added back if it is lost), so it never counts twice. | implemented |
| CTL-033 | Output shaping in this order: limit to 0–100 %, raise to the minimum opening while heating, limit the change to `max change per 30 min` pro rata, round to 1 %. The reported position only changes by at least 1 %, so rounding never makes the valve twitch; internally the controller keeps the unrounded value. Decisions and plans are only computed after start-up, once room temperatures are read. | implemented |
| CTL-034 | Without a target (central stop) the output is 0 %. With a silent sensor (safety) the output is the minimum opening, at least 20 %; the same holds Right after a restart, before the room temperature has been read, the controller keeps its last planned position (CTL-040) instead; only without one it uses the safe position. After a silent sensor recovers, the output goes straight to the computed position, without rate limit (like after a window, RUL-010): the safe position is no starting point to ramp from (field finding Roy: after a restart the plan crept down from 30 % to 0 % for 1.5 h while the room was too warm). A room above its target goes back at most to the last regulated position (CTL-043). | implemented |
| CTL-035 | Every result carries its parts (feed-forward, proportional, integral), the limits applied and the reason, so users can see why the valve would move. Without a feed-forward the attribute is empty and `feed_forward_missing` names the missing inputs (heat load, radiator output, flow temperature, room temperature). | implemented |
| CTL-036 | **Valve characteristic in two physical steps**; the feed-forward goes through both backwards (needed heat → flow → valve), the estimated output (MDL-013) forwards. (1) *Valve → water flow:* no flow up to the opening point (10 %, `TYPICAL_OPENING_POINT_PCT`, per thermostat CTL-024); above it `flow share = 1 − (1 − s)^k` with `s = (valve − opening point) / (100 % − opening point)`. Valve inserts release much of the flow in the first millimetres of lift, more so with a presetting. How much differs from valve to valve, so it is a house setting, *valve flow at 20 %* (default 30 %, `DEFAULT_FLOW_AT_REFERENCE_PCT`, CTL-014), from which `k` follows. The default lies between a valve whose flow follows its stroke (11 %) and the field finding (about 50 %), because too strong an assumption leaves rooms cold until the slow correction catches up. (2) *Water flow → heat:* with less water the water cools down more inside the radiator and gives off more heat per litre, so the output falls much less than the flow. Thermogeist solves the radiator equation (EN 442, exponent 1.3, logarithmic mean temperature difference) for the return temperature at that flow, from the flow temperature, the room temperature and the spread at full flow (measured, else 5 K, MDL-019; at most 90 % of flow minus room). This step follows the temperatures on its own: at 36.9 °C flow and 4.6 K spread half the flow gives 84 % of the heat. With the default the heat share at 40 °C flow and 5 K spread is 0 % at 10 % valve, about 70 % at 20 %, about 90 % at 30 %. Field finding (heat pump, 3 weeks at 37 °C flow, heat load confirmed by a heat meter): with the previous assumption (`heat share = √((valve − 10 %) / 90 %)`, a third at 20 %) the radiators were estimated at 1692 W while the heat pump delivered 3216 W; 80 % of the gap was in rooms whose valve stood at 20 % and that were still 0.5–1 K too warm. Learned per house from the heat pump's heat later, per thermostat after that (LRN-003). | implemented |
| CTL-038 | The feed-forward uses the flow temperature as a 30-minute moving average, not the momentary value. Field finding: at 6–9 K between water and room, the flow dropping from 31.5 to 28 °C moved the feed-forward from 26 % to 69 % within 25 minutes; heat-pump cycling and defrosting would make the plan jump. | implemented |
| CTL-039 | Flow temperature hygiene. Recommended is a sensor in the heating circuit (after a buffer, where the radiators get their water): when it drops during hot-water charging, opening the valves a little is correct compensation. If the chosen flow sensor sits at the heat generator outlet, it shows hot-water temperatures during charging; then an optional "heat generator state" entity lets Thermogeist hold the last valid value during hot water and defrost. In every case implausible values (below room temperature, above 70 °C, jumps of several K per minute) are discarded and the last valid value is held. Visible as attribute (`flow_held`, reason). | in progress (plausibility implemented; hold via generator state planned) |
| CTL-040 | The controller state is stored and restored after a restart, so a room does not relearn for hours: the slow correction (integral), whether it still holds the start value, the relaxed-minimum state and the last planned position. Saved at most once per minute (delayed write), when Home Assistant stops and when the integration is unloaded or reloaded (e.g. after editing a room). A state older than 24 h (named constant) is not restored: after a long outage the house has changed too much. After a restart the controller continues from the last planned position with its normal rate limit, so a restart never makes the plan jump (field finding: after restarts every room jumped from 30–50 % to 100 %, or to the safe 30 %, and crept from there). | implemented |
| CTL-041 | Diagnostic sensors per room for feed-forward, proportional and integral part (%), disabled by default, for history graphs. | planned |
| CTL-042 | The plan is recomputed at most once per minute; a changed reason (window, stop, safety) is applied at once. Sensor noise between those minutes is ignored. | implemented |
| CTL-043 | While the room is above its target, the output never increases, whatever the feed-forward says (limit `hold_when_warm`). After a window or the safe position the reference is the last regulated position from before (RUL-010, CTL-034). Field finding: a falling flow temperature pushed the plan from 30 to 54 % while the room was 0.3 K too warm. | implemented |
| CTL-044 | After a restart without a stored planned position (first start, state too old, valves changed), the controller starts from the valve position the thermostat reports (role `valve_read`), so the rate limit applies from the first step. Write-only settings (Sonoff `valve_opening_degree`) are not used as a start. Field finding: a restart made the valve jump from 30 to 54 %. | implemented |
| CTL-045 | When a room's valves change – a thermostat added, replaced or removed, or its roles or strategy edited – the stored controller state is not restored: the room starts fresh from the heat demand (feed-forward), or from a reported valve position (CTL-044). The learned correction belongs to the old valves and would otherwise hold a wrong position for hours. Detected by a key of devices, roles and strategy stored with the state; changes of the rated output do not count. Happens automatically, there is no button for it. | implemented |
| CTL-046 | Mirror image of CTL-043: while the room is more than the dead band below its target, the output never decreases, whatever the feed-forward says (limit `hold_when_cold`). Only near the target, inside the dead band below it, may the valve close early, so the room does not overshoot. After a window or the safe position the reference is the last regulated position from before (as CTL-043). Together: a room that is too warm never gets more heat, a room that is too cold never gets less. Field finding: the bathroom was 0.8 K too cold at noon, and the plan fell from 100 to 89 % because flow and outdoor temperature rose. | implemented |
| CTL-037 | Comfort beats the minimum opening: more than 0.5 K above the dead band, the valve may close below the minimum opening (limit `min_opening_relaxed`); the minimum applies again once the room is back at its target, at once and not ramped up by the rate limit: at or below the target the minimum opening is guaranteed (not already at the end of the dead band: an oversized radiator, or a bedroom warmed by sleeping people, would otherwise swing between the end of the dead band and the relax limit, always too warm, and CTL-043 would hold it at the relaxed position). Oversized radiators then cycle slowly, the honest consequence until the sizing diagnosis exists (DIA-001). | implemented |

Room heat capacity for τ (MDL-014): 46 Wh/(m²·K) of floor area – the "medium" construction class
of EN ISO 13790 (165 kJ/(m²·K)).

## Special cases

| ID | Requirement | Status |
|---|---|---|
| CTL-020 | Cycling only as a last resort when the room is heavily oversized. Always accompanied by the diagnosis "radiator too big" (DIA-001). | planned |
| CTL-021 | Do not operate near the opening point: the minimum opening stays well above the learned opening point plus its scatter. | planned |
| CTL-023 | Minimum opening per thermostat: opening point (CTL-024) + scatter + 5 % safety margin, once measured by calibration (CAL-005) or learned (LRN-003). Until then the house value applies, also when the user has entered an opening point: whether an entered value should raise the minimum is decided together with calibration (a user who sets the minimum at the opening point wants the valve to close). The source ("measured" or "house value") is visible per thermostat. The house value of 20 % (heat pump) is an informed estimate, not a calculation; on the Bosch HT II, 30 % has proven safe (flow starts at 10–20 %, 20 % not guaranteed). | planned |
| CTL-024 | **Opening point per thermostat.** The thermostat dialog has an optional field *valve opens from* (0–20 %, default 10 %, `TYPICAL_OPENING_POINT_PCT`): the valve position below which no water flows. It shifts step 1 of the valve characteristic (CTL-036): `s = (valve − opening point) / (100 % − opening point)`; the shape `k` from the house setting stays. The estimated output (MDL-013) uses it per thermostat; the feed-forward (CTL-030) uses the mean of the room's thermostats weighted by rated output, because all valves of a room get the same position. It does not change the minimum opening (CTL-023). The estimated output shows per radiator `opening_point_pct` and `opening_point_source` (`default` or `entered`; `measured` once calibration exists, CAL-005, which then replaces the entered value). A changed value restarts learning in the room (LRN-036) but keeps the controller state (it is not new hardware, CTL-045). Field finding (Sonoff TRVZB at 10 %): one radiator cold, two lukewarm; valves differ, and a lukewarm radiator gives about 3–6 % of its rated output, which the estimate showed as 0 W. | implemented |
| CTL-022 | Always approach target positions from the same direction to avoid gear backlash. Do not readjust below the backlash size. | planned |

## Deliberately not

| ID | Approach | Status | Reason |
|---|---|---|---|
| CTL-090 | Pure on/off control | rejected | Thermogeist aims for calm rooms and quiet valves: graded valve positions keep the temperature steady, on/off makes it swing |
| CTL-091 | Full model predictive control (MPC) | rejected (for now) | Thermogeist aims for decisions users can follow; MPC is hard to explain. Possible later as an option |
