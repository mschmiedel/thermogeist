# Actuators (thermostats)

A thermostat is described by **roles**: which Home Assistant entity does what. Two generic kinds
cover every device; **device profiles** fill in the roles for known models and stay editable.
The controller always outputs a heat demand of 0–100 % (ARC-004); the roles decide how it is
applied.

## Roles and kinds

| ID | Role | Meaning | Status |
|---|---|---|---|
| ACT-001 | `climate` (required) | the thermostat's climate entity: setpoint, local temperature | implemented |
| ACT-002 | `valve_read` | valve position can be read (%) | implemented |
| ACT-003 | `valve_write` | valve position while heating can be set (%) | implemented |
| ACT-004 | `valve_min` | minimum opening stored on the device, a fallback that works without HA. A profile can mark it as inverted (the device stores the closing degree, minimum opening = 100 − value). | implemented |
| ACT-005 | `external_temperature` | external room temperature can be passed to the device | implemented |
| ACT-006 | `child_lock` | child lock can be switched | implemented |
| ACT-007 | `calibration_trigger`, `calibration_status` | stroke calibration can be started and followed | implemented |
| ACT-009 | `setpoint_source` | device reports where a setpoint came from | rejected: Thermogeist detects changes on the device by comparing with the value it last wrote (OVR-001), which works with every thermostat and needs no extra field; with the setpoint strategy the display is ignored anyway (OVR-004) |

| ID | Kind | Requirement | Status |
|---|---|---|---|
| ACT-020 | Setpoint-based | Only `climate` is required. Works with every thermostat. | implemented |
| ACT-021 | Valve-based | `valve_write` is set and the strategy is not *setpoint* (ACT-050). Enables direct valve control (ACT-010). | implemented |

## Device profiles

| ID | Requirement | Status |
|---|---|---|
| ACT-030 | Profiles are JSON files in `custom_components/thermogeist/device_profiles/`, one per model: matching rules (manufacturer, model id), kind, role mapping per source (`z2m`; `zha` later), quirks and documentation notes. Contributions via pull request. | implemented |
| ACT-031 | When a thermostat is assigned, Thermogeist reads manufacturer and model id from the HA device registry and picks the matching profile; without a match it suggests the setpoint-based kind. | implemented |
| ACT-032 | Roles are resolved to entities of that device: the `climate` role by domain, the others by the Zigbee2MQTT expose name contained in the entity's unique id (`<ieee>_<expose>_zigbee2mqtt`). | implemented |
| ACT-033 | Every resolved role is shown pre-filled in the dialog and can be changed or cleared by the user. Any entity of a fitting domain may be chosen, also from another device (some integrations, e.g. Bosch Smart Home, put climate and valve entities on separate devices). The chosen profile is shown on the thermostat. | implemented |
| ACT-035 | Each role is checked for plausibility when saving: valve roles need a percentage (unit %), the external temperature a temperature. Implausible choices are rejected at the field with an explanation. | implemented |
| ACT-036 | The entity chosen for `valve_write` cannot also be chosen for `valve_read`: it usually only echoes what Thermogeist wrote and is no valve position. Exception: the device profile maps both roles to the same entity because the device keeps regulating that value itself (Bosch BTH-RA `pi_heating_demand`). The dialog rejects it at the field with an explanation. | implemented |
| ACT-034 | For a Zigbee2MQTT device without a profile, Thermogeist reads its exposes from the retained topic `<base>/bridge/devices` of the MQTT integration (subscribed as `+/bridge/devices`, so a changed base topic needs no setting). The device is found by its IEEE address, which is part of the Home Assistant unique ids. Without the MQTT integration, or for a device Zigbee2MQTT lists as unsupported, nothing changes: the generic setpoint kind (ACT-020) applies. | implemented |
| ACT-037 | Roles are derived from the exposes by name, type, unit and access (settable for write roles): `valve_opening_degree`, `pi_heating_demand`, `heating_valve_position`, `valve_position`, `position` (numeric, %, settable) → `valve_write`; reported valve values → `valve_read` only if they are not the write expose (ACT-036); `valve_closing_degree` (inverted) and `idle_valve_position` → `valve_min`; `external_temperature_input`, `remote_temperature`, `external_measured_room_sensor`, `external_temperature` (numeric, °C, settable) → `external_temperature`; `child_lock` → `child_lock`; calibration triggers and states by name. The mapping is a table in the code, documented here; unknown exposes are ignored. | implemented |
| ACT-038 | A device profile always wins over the automatic detection. The dialog says which applies: the profile's name, or "detected from Zigbee2MQTT – not tested". Automatically detected thermostats get no device settings (ACT-042): changing settings of an untested device could switch off functions Thermogeist does not know about. | implemented |
| ACT-039 | The mapping table and the profiles credit Zigbee2MQTT / zigbee-herdsman-converters (CREDITS.md). Profiles are added for widespread models with quirks that the automatic detection cannot know (candidates: Danfoss Ally, Eurotronic Spirit, Aqara E1, Tuya TS0601), each marked as tested or untested. | planned |

Initial profiles: Sonoff TRVZB, Sonoff TRV-ZBT (Gen2), Bosch BTH-RA.

## Strategies

| ID | Strategy | When | Status |
|---|---|---|---|
| ACT-010 | Direct valve control | `valve_write` available | implemented |
| ACT-011 | Setpoint modulation | setpoint only, but device temperature readable; gain k is learned | planned |
| ACT-012 | Time-proportional | setpoint only, nothing else reliable | planned |
| ACT-013 | The active strategy and its resolution are visible per room (e.g. "setpoint modulation, ±15 %") | always | planned |
| ACT-014 | Observe mode (default for new rooms): the controller runs and shows the planned position and reason, but nothing is written to the device. The planned position shows attribute `mode`: `observe` or `control`. Control is switched on per room (M4). | always | implemented |
| ACT-015 | In observe mode each thermostat with `valve_read` shows its actual valve position next to the planned one, so users can compare Thermogeist with their current regulation. | always | implemented |
| ACT-016 | A thermostat without `valve_read` but with `valve_write` and `valve_min` (Sonoff TRVZB, TRV-ZBT) has its valve position derived: the opening position while its climate entity reports `hvac_action: heating`, the closing position (inverted if the profile says so) while it reports `idle` or `off`, unknown otherwise. Such devices move between the two positions with their own controller and report no valve position. The *Valve position* entity shows it with `source: derived` and the `hvac_action`; the estimated output (MDL-013) and the sizing operation check (DIA-015) use it. The controller start after a restart (CTL-044) still uses reported positions only. | always | implemented |
| ACT-017 | **Minimum firmware from the profile.** A profile may name the oldest firmware with which all its features work (`min_firmware`, e.g. `"1.3.0"`). Thermogeist compares it with the firmware Home Assistant shows for the device (device registry `sw_version`), at start and whenever the device entry changes. If it is older, a repair issue (warning) per thermostat says: please use at least firmware X.Y.Z, otherwise some features may be missing; it disappears once the device reports a newer version. Thermogeist knows no feature per version and changes nothing in the control because of it. Versions are compared as dotted numbers; a version that cannot be read (missing, text only) gives no warning. | always | implemented |

## Setpoint strategy (first version)

| ID | Requirement | Status |
|---|---|---|
| ACT-050 | Per thermostat a control strategy: *automatic* (valve if `valve_write` exists, else setpoint), *valve* or *setpoint*. Shown on the thermostat. | implemented |
| ACT-051 | Setpoint strategy with external temperature input: the room temperature is sent to the device and its setpoint is the room target; the device regulates on the real room temperature with its own controller. | implemented |
| ACT-052 | Setpoint strategy without external input: the device setpoint is the room target plus the measured difference between the device's own temperature and the room sensor (30-minute average), so the device aims at the right room temperature. Limited to 5–30 °C, rounded to 0.5 K. The device display then shows the corrected value. | implemented |
| ACT-053 | Setpoint writes are bundled like valve writes: only changes of at least 0.5 K, at most every 10 minutes; window, stop and safety at once (window/stop: 5 °C). | implemented |
| ACT-054 | Limits of the setpoint strategy are explicit: no minimum opening and no calm valve movement – the device's own controller decides. Shown on the thermostat (`strategy: setpoint`). | implemented |
| ACT-055 | While the room should heat, a thermostat whose climate entity is in mode `off` is switched back to `heat` before its setpoint is written, and the setpoint is written again. Bosch Smart Home switches its room climate to `off` when it gets 5 °C (window, stop); a later setpoint alone does not switch it back. | implemented |
| ACT-056 | Setpoint strategy: correction for a lasting gap. A thermostat whose own controller has no integral part (Bosch Smart Home, first generation, TST-012) settles below the setpoint when the radiator is tight, with the valve not fully open: sending the room target cannot close the gap (SCN-DEV-006). When the room stays clearly below its target for hours while the device does not open fully, the device setpoint is raised step by step (and lowered again once the room is back), within the limits of ACT-053. Thresholds to be set with the device model. | planned |

## Heaters with stages

Heaters that Thermogeist switches instead of moving a valve: a smart plug or relay in front of a
fan convector, an infrared panel, an electric towel rail, a fan heater with several stages. A
heater has 1 to N stages; a plain on/off heater is the case N = 1. Thermogeist knows no device:
how a stage is recognised or set on a particular heater is the user's template (ACT-066,
ACT-067), Thermogeist only talks to that interface.

| ID | Requirement | Status |
|---|---|---|
| ACT-060 | A heater with stages: a switch (`switch` or `input_boolean`, required) and a number of stages from 1 to 5 (`HEATER_STAGES_MAX`; no common heater has more), default 1. Added through the room's gear menu ("Add heater"), changed and removed there like thermostats. A room has either thermostats or heaters (see ACT-068); the dialog rejects mixing them with an explanation. | implemented |
| ACT-061 | Energy source per heater: *heating circuit* (output depends on the flow temperature like a radiator, MDL-012; the house's flow temperature and spread apply) or *direct* (fixed output, independent of the flow temperature, e.g. infrared). Without it the feed-forward and the house balance would mix up heating water and electricity. | implemented |
| ACT-062 | Heat output per stage in W, one value per stage, rising from stage to stage (`heater_outputs_rising`). For *heating circuit* the value at 75/65/20 °C like radiators, for *direct* the output itself. Optional: the output while the heater is switched off (e.g. water flowing through a plinth heater whose fan stands), default 0 W, below the first stage. Optional for *heating circuit*: the exponent of the output curve, default 1.3 (radiators, EN 442), range 0.8–2.0; fan convectors ≈ 1.0. The available output of a stage is `output · (ΔT / 49.8 K)^exponent` as in MDL-012; *direct* outputs are used as entered. The power a heater draws (e.g. 11 W for a fan) is not its heat output and is not asked. | implemented |
| ACT-063 | Control by time-proportional switching between two neighbouring stages. The room controller (CTL-030 to CTL-046) plans a share of the room's maximum output in % (feed-forward: net demand / sum of the top stages' available output, linear, without valve characteristic); every heater gets that share of its own top stage. The heat is placed between the stage below and the stage above it (stage 0 = off, with the output while off): the share of time on the upper stage is `(heat − lower) / (upper − lower)`. Cycle 20 min (`HEATER_CYCLE`), minimum time on each of the two stages 5 min (`HEATER_MIN_RUN`), so relay and fan do not switch every minute; a part a cycle cannot run because of the minimum time is carried over to the next cycle, so a small demand is still met on average. A new plan applies from the next cycle. Window and central stop switch to off at once; a silent room sensor runs the safe share (CTL-034) like a radiator; the frost guard (RUL-015) works through the room target. The minimum valve opening (CTL-010) does not apply to rooms with heaters: it protects the water flow through valves. | implemented |
| ACT-064 | Fault detection with the stage sensor (ACT-066): switched on, but the stage sensor has reported 0 for 3 minutes in a row (`HEATER_FAULT_AFTER`; counted from the later of switching on and the sensor reaching 0) → problem binary sensor (for the user's own notifications), repair issue and logbook entry; while the problem lasts no heat is counted for this heater (MDL-013). Cleared as soon as the sensor reports a stage again. A short 0 (stage changed by hand on the device, a single reading of the plug) is no fault (field finding: switching a plinth heater from stage 2 to 1 passes 0 W for a few seconds and raised the problem at once). Without a stage sensor there is no fault detection. | implemented |
| ACT-065 | Each heater shows its current stage as a sensor, with attributes `planned_stage`, `lower_stage`, `upper_stage`, `upper_share_pct` (share of time on the upper stage), `cycle_started`, `on_since`/`off_since`, `heat_output_w` (available output of the current stage), `stage_source` (`stage_sensor`, `stage_setter` or `switch`), energy source, outputs per stage and exponent. The room shows *Planned heat share* (the controller's plan in %, with the same parts as the planned valve position) instead of the planned valve position. | implemented |
| ACT-066 | Optional stage sensor: an entity whose state is the running stage as a whole number, 0 = not running, up to N. Typically a template the user builds, e.g. from the power of a smart plug: below 5 W → 0, below 16 W → 1, otherwise 2. Values outside 0…N, or not a whole number, count as unknown. When present it decides the current stage; without it: off while the switch is off, otherwise the last stage set (ACT-067), otherwise stage 1. | implemented |
| ACT-067 | Optional stage setter: a `number` or `input_number` entity that takes the stage 1…N. Thermogeist writes the stage number only; the user's template number or script translates it to the device (two relays, an IR command, a fan preset). With a setter Thermogeist chooses the two stages around the demand (ACT-063); without one it switches between off and the stage the heater runs on (from the stage sensor, the last one seen; before any is seen the top stage). With more than one stage, a stage sensor or a stage setter is required (`heater_needs_stage_entity`), otherwise Thermogeist cannot know which output is running. | implemented |
| ACT-068 | Heaters together with thermostats in one room (e.g. a fan as booster on a radiator with a valve): which actuator works first. | planned |
| ACT-069 | In observe mode the heater shows its planned stage, nothing is switched. In control mode the switch and the setter are set every minute when they differ from the plan (a relay has no battery to spare); their previous states are stored and restored when control stops or the heater is removed (ACT-008). The radiator sizing (DIA-012 to DIA-015) is not done for rooms with heaters: it assumes radiators with valves. | implemented |

## Control mode (M4)

| ID | Requirement | Status |
|---|---|---|
| ACT-040 | Per room a switch "Control" (default off = observe). Only rooms with control on write to their thermostats. The state survives restarts. | implemented |
| ACT-041 | Valve-based thermostats get, while controlled: the planned position on `valve_write`, translated to the thermostat's opening point and with the dead zone below it (CTL-024, CTL-025; only when it differs by at least 1 %), the thermostat's own minimum opening (CTL-026) on `valve_min` (inverted if the profile says so), the room temperature on `external_temperature` (on change by ≥ 0.1 K and at least every 20 min), and the room target as setpoint on the climate entity so the display stays honest. Central stop sets the valve to 0 %. | implemented |
| ACT-042 | Profiles may list device settings needed for control (e.g. Bosch `operating_mode: manual`, Sonoff `smart_temperature_control: off`, `temperature_sensor_select: remote_temperature`). They are applied when control starts; the previous values are stored and restored when control stops or the thermostat is removed (ACT-008). | implemented |
| ACT-049 | While a room is controlled, the device settings of ACT-042 are checked on every apply (once per minute). A setting the device changed back – typically by a firmware update or a restart of the thermostat (field finding: three Sonoff TRVZB fell back to `temperature_sensor_select: local_temperature` and an external temperature of 0) – is set again at once, with a logbook entry. Likewise the external temperature is sent again at once when the device changes it to a value more than 0.5 K away from the last one sent. A device that changes a setting after Thermogeist's write gets it again at once; a device that reports its old value again after the write (the write was lost, e.g. during a firmware update) gets it again at most every 10 minutes (`SETTING_RETRY_AFTER`). A device that reports nothing is not rewritten (battery). | implemented |
| ACT-043 | Write verification: if a valve-based thermostat reports a position more than 5 % away from the last written one for longer than 5 minutes, Thermogeist writes again, at most 3 times per hour. If that is exceeded, the room switches back to observe, the logbook explains why (`device_overrides_valve`) and a repair issue appears. | implemented |
| ACT-044 | Setpoint-based thermostats are controlled with the setpoint strategy (ACT-050 to ACT-054). | implemented |
| ACT-047 | Valve confirmation per thermostat: "Confirm valve position every … minutes" in the thermostat dialog, pre-filled from the profile (`valve_write_refresh_minutes`; Bosch BTH-RA: 10), empty = off. The unchanged position is resent at that interval; confirmations do not count as rewrites (ACT-043). Field finding: the Bosch drops an external valve position exactly 15 minutes after the last write. | implemented |
| ACT-048 | Each thermostat shows what Thermogeist did: `last_write` (time) and `last_write_value`, `last_confirmation`, `rewrites_last_hour`, `valve_refresh_minutes` – as attributes of its kind sensor. | implemented |
| ACT-046 | Valve writes are bundled to spare motor and battery: a new position is written when it differs by at least 3 % and the last write is at least 10 min ago, or by at least 1 % after 30 min. Window, stop and safety are written at once, and so is the way back (window closed again). Field finding: 1 % steps every 3 minutes during a ramp were too many. | implemented |
| ACT-045 | Writes only start 90 s after Home Assistant started (`startup_hold`), so devices are available and no stale values are sent. | implemented |

## Devices

### Sonoff TRVZB (Zigbee2MQTT) – primary target

| ID | Implementation | Status |
|---|---|---|
| ACT-100 | Setpoint on the TRV = room setpoint (display stays honest). | implemented |
| ACT-101 | `valve_opening_degree` = position while heating (from the controller). | implemented |
| ACT-102 | `valve_closing_degree` = 100 − the thermostat's minimum opening (CTL-026; fallback, works without HA). Whenever the planned position is below the minimum opening (room clearly too warm, CTL-037, held there by CTL-043, window, central stop), it follows the position last written to `valve_opening_degree`, because the device rests on it as long as the room is above its setpoint; once that position is back at or above the minimum it returns to the minimum opening. Following the written position, not the plan, bundles the closing degree like the valve (ACT-046): it changes only together with a valve write, so at most every 10 minutes in steps of at least 3 % (urgent changes at once). Field finding: following the plan, which moves in 1 % steps, changed the closing degree about every 3 minutes and ran the motor each time (Büro: 13 runs in 37 minutes; its batteries were empty after a week). | implemented |
| ACT-103 | `external_temperature_input` + `temperature_sensor_select: remote_temperature`, fallback via `remote_source_offline`. | implemented |
| ACT-104 | `smart_temperature_control` off, built-in schedule off, built-in window detection off, `temperature_accuracy` −0.2 K (the smallest value). The TRVZB only opens to `valve_opening_degree` while it heats, and with the factory −1 K it starts heating only 1 K below its setpoint; until then it rests at the minimum opening although Thermogeist plans more (field finding Alex: 0.9 K too cold, plan 74 %, valve at 30 %). Firmware without `temperature_accuracy` simply has no such entity and the setting is skipped. | implemented |
| ACT-105 | Minimum firmware: the profile names it (`min_firmware`, here 1.3.0: valve degrees need 1.1.4, `temperature_accuracy` 1.3.0). The general rule is ACT-017. | implemented |

### Sonoff TRV-ZBT (Gen2, Zigbee2MQTT)

| ID | Implementation | Status |
|---|---|---|
| ACT-110 | Like TRVZB, using `heating_valve_position` / `idle_valve_position` (not inverted) and `valve_travel_calibration`. | planned |

### Bosch Radiator Thermostat II (BTH-RA, Zigbee2MQTT)

| ID | Implementation | Status |
|---|---|---|
| ACT-120 | Valve position via `pi_heating_demand` (read and write) in `operating_mode: manual`; the device keeps it for 15 minutes, so it is confirmed every 10 minutes (ACT-047). | implemented |
| ACT-121 | Send `remote_temperature` at least every 30 min, otherwise the device falls back to its own sensor. | implemented |
| ACT-122 | Calibration via `valve_adapt_process`, status via `valve_adapt_status`. | planned |
| ACT-123 | No minimum opening on the device: when HA is down, the device regulates on its own. Shown as a limitation in the UI. | planned |
| ACT-124 | Detect manual operation via `setpoint_change_source`. | rejected (see ACT-009) |

### Generic `climate` entity

| ID | Implementation | Status |
|---|---|---|
| ACT-130 | Setpoint-based kind; strategy setpoint modulation or time-proportional follows in M4. | planned |
