# Rules, groups, schedules

## House level and inheritance

| ID | Requirement | Status |
|---|---|---|
| RUL-001 | Hierarchy house → group → room. Groups are free-form (e.g. floor, bedrooms). A room belongs to at most one group. | planned |
| RUL-002 | Every setting shows its effective source ("inherited from house", "set in group Bedrooms", "overridden in room"). | planned |
| RUL-003 | Central mode for the whole house: `auto` / `stop` / `frost_protection`. Survives restarts. Default `auto`. | implemented |
| RUL-004 | Frost protection setpoint 7 °C (named constant). Common TRV frost settings are 5–8 °C; 7 °C keeps a margin for poorly insulated rooms. | implemented |
| RUL-005 | Central mode `holiday` for absences of several days (RUL-050 to RUL-058). | implemented |

## Rules

| ID | Rule | Status |
|---|---|---|
| RUL-010 | Window: rooms may have window contacts (binary sensors, optional). Any contact open for 30 s → reason `window_open`, target frost protection, valve 0 % at once (no rate limit). Closed again → at once back to the position the controller computes now, without rate limit or slow ramp-up (field finding: a window open since start-up made the dining room ramp up from 0 % at 10 % per 30 minutes). CTL-043 still applies: a room that is above its target goes back at most to the last regulated position from before the window (field finding: a window open for 20 s in a room 0.6 K too warm moved the plan from 61 to 90 %). Delays configurable with RUL-014, frost guard with RUL-015. | implemented |
| RUL-014 | Window delays: *close after* (window open this long → valve closes, default 30 s) and *resume after* (all contacts closed this long → back to normal, default 10 s). The resume delay bridges switching from fully open to tilted, which passes through "closed" for a moment; a contact re-opening during it keeps the valve closed. Both are number entities (0–600 s): on the house as control settings (reset with the house's reset button), and on every room with window contacts, where they show the house value until changed (attribute `source`: house or room); a room button puts them back to the house value. Replaces the fixed 30 s / 0 s of RUL-010. | implemented |
| RUL-015 | Frost guard while a window is open: if the room falls below the frost protection setpoint (RUL-004, 7 °C), the room is heated towards it although the window is open; above 8 °C (1 K hysteresis, named constant) the valve closes again. Setpoint thermostats get 7 °C instead of 5 °C while the guard is active. Visible as reason parameter `frost_guard` on `window_open` and in the logbook. | implemented |
| RUL-011 | Away: setback, limited to max. 2 K in the heat-pump profile. | planned |
| RUL-012 | Start-up delay after an HA restart until devices are available (`startup_hold`). | implemented |
| RUL-013 | Sensor failure: the room's reason is `safety_sensor_stale` when the room temperature sensor has been unavailable (or not a number) for 15 min (`SENSOR_UNAVAILABLE_AFTER`), or has not reported a valid value for 6 h (`SENSOR_SILENT_AFTER`). Many sensors report only when the value changes (field finding: SwitchBot Meter Plus stayed silent for up to 4.4 h in a calm night with a working battery, and six rooms fell to the safe position for up to 5.5 h with a 60-minute limit); a dead battery or lost radio shows up as *unavailable* in Home Assistant within minutes. The 6 h limit still catches a sensor that freezes without becoming unavailable. A sensor that is unavailable at start-up gets the full grace period. The safe state is the minimum opening. Attributes say which limit applied (`cause: unavailable` or `silent`). | implemented |

## Target chain

How a room's target comes about, shown step by step so nobody has to guess why a room aims for
17 °C while its setpoint is 21 °C. Safety, central stop, frost protection and open windows are not
part of the chain: they replace the target as before (RUL-030).

| ID | Requirement | Status |
|---|---|---|
| RUL-060 | **Base and layers.** A room's target starts from its base, today the room setpoint (OVR-012). Layers are applied in a fixed order; each comes from one source and does one of three things: *shift* by a number of kelvin, *set* an absolute value (replaces the result so far), or *limit* to a minimum or maximum. Only these three kinds, so the result stays easy to follow. The holiday is the first layer: shift by − holiday setback, limit to at least the holiday floor, limit to at most the base (RUL-051, unchanged behaviour). A manual target during the holiday (RUL-055) replaces the chain's result. | implemented |
| RUL-061 | **Visible.** The room's climate entity and its active reason carry the chain: `target_explained`, a short text such as `21 → holiday -4 K = 17 → floor ≥ 15 = 17`, and `target_chain`, the steps as data (source, kind, value, result, whether the step changed the value). A limit that did not change anything is shown as such, so it is clear which layer decided. | implemented |

## Holiday

A holiday saves energy only when the house really cools down, which takes days, not hours
(heat pump houses cool by a few tenths of a kelvin in a working day). So the holiday is a mode
for absences of several days with a deeper setback than the profile's max. setback (CTL-010),
and the house heats up again in time before the end. Short absences are RUL-011.

| ID | Requirement | Status |
|---|---|---|
| RUL-050 | **Start and end.** The holiday starts when the central mode is set to `holiday`. The house has a date-and-time entity *Holiday until*. The end is stored and survives restarts. If the end lies in the past (or is unset) when the holiday is selected, the holiday has no end and is cleared; it then lasts until the central mode is changed. A button *Holiday: no end date* clears the end. Starting the holiday writes one house logbook entry with what happens: the end (or "no end"), the setback, the floor and when heating up starts, e.g. "holiday until 05.01. 00:00: rooms 4 K lower, not below 15 °C; heating up from 04.01. 00:00". | implemented |
| RUL-051 | **Holiday target per room:** room setpoint minus the *holiday setback*, but not below the *holiday floor*, and never above the room's own setpoint: `min(setpoint, max(setpoint − setback, floor))`. Example with 4 K and 15 °C: 22 → 18, 21 → 17, 17 → 15, 12 → 12. The floor protects cool rooms from damp walls and mould: below about 15 °C the risk rises clearly on cold outer walls, while the frost protection (7 °C) only protects against frost. A room set lower on purpose (store room at 12 °C) is not heated up to the floor. | implemented |
| RUL-052 | **Settings** on the house device, editable like the other control settings (CTL-014): *holiday setback* (default 4 K for every heating type, 0–8 K, `HOLIDAY_SETBACK_K`: a holiday lasts days and the house heats up in time before the end, so the 2 K limit of the heat-pump profile for short setbacks does not apply), *holiday floor* (default 15 °C, 7–20 °C, `HOLIDAY_FLOOR_C`), *holiday heat-up time* (heat pump 24 h, boiler 8 h, direct electric 4 h, 0–72 h). The heat-up times are starting values: a heat pump brings a cooled house back slowly at a low flow temperature, a boiler and electric heaters faster. They are replaced by the learned heat-up rate later (LRN-005). | implemented |
| RUL-053 | **Heating up before the end.** From *end − heat-up time* the rooms aim for their room setpoint again (reason `holiday_preheat`), so the house is warm on arrival. A house logbook entry marks the start. A house sensor *Heating up from* (timestamp) shows when that is, unknown without an end. Without an end there is no heating up in advance. | implemented |
| RUL-054 | **End.** At the end the central mode goes back to `auto` by itself, the end and all room overrides of the holiday (RUL-055) are cleared, and a house logbook entry says so. If Home Assistant was off at the end, this happens right after the start. Changing the central mode by hand also clears the room overrides. | implemented |
| RUL-055 | **Turning a thermostat during the holiday.** The display of a valve-based thermostat shows the holiday target (OVR-004), so a turned knob means that target: the value becomes the room's target until the holiday ends (19 °C → the room heats to 19 °C, 10 °C → it stays at 10 °C), the room setpoint stays unchanged and applies again with the heating up. Reason `holiday` with parameter `manual`, plus a logbook entry. During the heating up the display shows the room setpoint again, so a turned knob changes the room setpoint as usual (OVR-001). Setpoint thermostats keep ignoring their knob (OVR-004). A change of the room setpoint in Home Assistant during the holiday changes the room setpoint, which applies after the holiday; the room's climate entity shows the room setpoint, not the holiday target. Room overrides survive restarts. | implemented |
| RUL-056 | **Visible.** Reasons `holiday` (notice; parameters `setback_k`, `floor_c`, `until`, `manual`) and `holiday_preheat` (info; `until`) with FAQ pages. The room's target sensor shows the holiday target; the thermostats get it as setpoint (ACT-041, ACT-050). The room's climate entity has the attributes `effective_target` and `active_reason`, so a thermostat card can show what applies right now (also for frost protection and open windows). | implemented |
| RUL-057 | **Precedence.** Safety, central stop and frost protection win over the holiday. An open window wins, too: the valve closes as usual (RUL-010). Learning pauses, because the reason is not `setpoint` (LRN-030). | implemented |
| RUL-058 | **Signal for the heat generator.** Thermogeist never writes to the heat generator (MDL-017). Lowering only the rooms leaves the heat generator at its full flow temperature: the valves throttle, little heat is taken and a heat pump cycles. So the house has a binary sensor *Holiday setback active*: on while the holiday target applies (RUL-051), off from the start of the heating up (RUL-053), at the end and outside the holiday. Attributes `setback_k`, `until`, `preheat_from`. It goes off with the heating up, not at the end, so the heat generator has its full flow again while the rooms heat up. The docs show an automation that lowers the heating curve while it is on (example: Panasonic Aquarea via HeishaMon zone offset). | implemented |

## Schedules

| ID | Requirement | Status |
|---|---|---|
| RUL-020 | Schedules at house or group level, overridable per room. | planned |
| RUL-021 | In the heat-pump profile, changes are applied as a ramp, not a step. | planned |
| RUL-022 | Optional: use existing HA `schedule` entities as a source. | planned |

## Precedence

With several reasons active at once (highest first):

1. Safety (sensor failure, frost protection)
2. Central mode stop and frost protection
3. Window
4. Holiday, with its room overrides (RUL-055)
5. User override
6. Away
7. Schedule

| ID | Requirement | Status |
|---|---|---|
| RUL-030 | The precedence order is fixed and documented. `active_reason` shows the effective reason. Other active reasons as an attribute follow later. | implemented |
