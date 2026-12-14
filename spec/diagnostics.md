# Diagnostics

## Radiator sizing per room

Can the radiators of a room hold its setpoint on the design day? Two sources:

1. **Static** from inputs (MDL-015): the room's demand on the design day compared with what its
   radiators deliver at the flow temperature of that day. The flow temperature is never asked
   for; it comes from the learned heating curve (DIA-014).
2. **Operation:** the valve stays wide open in cold weather and the room still does not reach its
   setpoint (DIA-015). This can only say "undersized"; it wins over the static result.

Later: extrapolate the average opening of steady phases to the design day (DIA-006).

| ID | Classification | Criterion | Status |
|---|---|---|---|
| DIA-001 | heavily oversized | load on the design day < 30 % of the radiator output | implemented |
| DIA-002 | right size | 30–90 % | implemented |
| DIA-003 | tight | 90–100 % | implemented |
| DIA-004 | undersized | > 100 %, or the operation check (DIA-015) | implemented |
| DIA-005 | not assessable | heat load, radiator output or flow temperature (sensor or entered heating curve, MDL-019) missing, or the heating curve not learned yet; the attribute `missing` says what is missing | implemented |
| DIA-006 | (empirical) | Average opening in steady phases plotted against the outdoor temperature and extrapolated to the design day, with precedence over the static result. Needs at least 5 steady days below 5 °C. | planned |

Load on the design day = `H · (setpoint − design outdoor temperature) / available output`, where
`H` is the heat loss coefficient (MDL-010), the setpoint is the room's own setpoint (what the
user wants, not the design indoor temperature), and the available output is MDL-012 at the
learned design-day flow, with the room at its setpoint and the spread the controller uses
(measured, else 5 K). Devices that heat the room (MDL-040) are not counted: they cannot be relied
on. The oversizing factor (MDL-015) is the inverse: available output / demand.

| ID | Requirement | Status |
|---|---|---|
| DIA-010 | The message depends on the profile. With a heat pump, oversizing is a reserve, not a fault (attribute `note: reserve`, no repair issue). | implemented |
| DIA-011 | If all assessable rooms (at least 2) are heavily oversized, a house-level repair issue says the flow temperature is probably higher than needed, without touching the heating system. For every profile: with a heat pump a lower flow saves the most. Once the suggested heating curve (DIA-053) exists, the issue names its two points. | implemented (naming the suggested curve planned) |
| DIA-012 | Per room with thermostats a sensor *Radiator size* (`radiator_sizing`, enum of DIA-001 to DIA-005) with attributes `load_pct`, `factor`, `confidence`, `basis` (`static` or `operation`), `cause`, `design_flow_c`, `design_demand_w`, `design_output_w`, `full_open_hours` and, if any, `missing` and `note`. Recomputed every hour and at start-up. | implemented |
| DIA-013 | Repair issues with a link to the FAQ entry: *undersized* for every profile; *heavily oversized* only for boiler and direct electric (DIA-010); the house-level issue of DIA-011. An issue disappears as soon as its condition is gone. | implemented |
| DIA-014 | Learned heating curve: once per hour the median flow (plausible values, CTL-039) and the mean outdoor temperature of that hour, only while heating ran (median flow at least 5 K above the mean room temperature of the house, `HEATING_RUNNING_MARGIN_K`). A straight line through the hours of the last 60 days (least squares) gives the flow at the design outdoor temperature. Learned once there are at least 48 hours and the outdoor temperatures span at least 5 K, and the line falls with rising outdoor temperature; until then "not assessable". `confidence` from how far the line is extended below the coldest hour seen: up to 5 K *high*, up to 15 K *medium*, beyond *low*. The hours survive restarts. House sensor *Flow on the design day* with `slope_k_per_k`, `hours`, `outdoor_min_c`, `outdoor_max_c` and `confidence`. Without a flow sensor the entered heating curve (MDL-019) takes the place of the learned one: confidence high, attributes `source: heating_curve` and the two points. | implemented |
| DIA-015 | Operation check: an hour counts as "fully open in the cold" when for at least 90 % of its minutes the valve was at least 95 % open, the room was more than 0.5 K below its target, the outdoor temperature was below 5 °C and the active reason was `setpoint` or `manual_override`. The valve is the reported position if a thermostat reports one, else the planned position while Thermogeist controls the room; in observe mode without a reported position the hour does not count. At least 6 such hours in the last 7 days mean *undersized* with `basis: operation`. The hours survive restarts. | implemented |

`cause` names the probable cause (see below): `radiator_small` when the static result is
undersized, `input_or_hydraulics` when only the operation check says undersized (DIA-023),
`flow_high` for heavily oversized rooms when all rooms are (DIA-011), `radiator_large` for other
heavily oversized rooms.

## House balance

| ID | Requirement | Status |
|---|---|---|
| DIA-040 | Compare measured house heat output (MDL-017) with the sum of learned room losses plus the share outside Thermogeist. Show how much of the heat the room models explain, and hint when MDL-009 looks wrong. | planned |
| DIA-041 | Heat output clearly above room demand while rooms stay cold points to losses outside the rooms (e.g. pipes in an unheated basement). | planned |
| DIA-042 | The heating water is visible on the house device: flow, return and spread as sensors (only those whose source sensors are configured; spread needs both), showing the averaged values the controller actually uses (not the raw sensors), with the source entity as attribute. | implemented |

## Suggested heating curve

What is the lowest heating curve with which every room still reaches its setpoint? Thermogeist
computes it from what the rooms have actually needed (learned demand, LRN-032), not from fixed
inputs. So it moves with the house: better insulation, a new radiator or a changed setpoint
shifts it. It is a **suggestion for people**: the user decides whether to set it on the heat
generator.

| ID | Requirement | Status |
|---|---|---|
| DIA-050 | **Per room.** For an outdoor temperature `Ta`, a room needs `Q = H · (setpoint − Ta) · learned demand factor` (MDL-010, LRN-032; of day and night the larger factor, the curve has to serve both). Its radiators must deliver `Q` with the valves at most at the reserve position of 80 % (`CURVE_SUGGESTION_VALVE_PCT`: room left to heat up after a setback and to absorb weather changes), i.e. with the share of the full output that the assumed valve characteristic gives there (CTL-036, MDL-013). Inverting MDL-012 gives the needed difference between radiator and room, `ΔT = 49.8 K · (Q / usable output)^(1/1.3)`, and the needed flow `setpoint + ΔT + spread / 2` (spread measured, else 5 K, MDL-019). Heaters with energy source *direct* (ACT-061) and devices that heat the room (MDL-040) are not counted. | planned |
| DIA-051 | **House curve.** For each outdoor temperature the highest needed flow over all assessable rooms; that room is the *critical room*. Computed at two points like the entered curve (MDL-019): cold point at the design outdoor temperature (MDL-003), mild point at 10 °C (`CURVE_SUGGESTION_MILD_C`), each with its critical room. The flow is limited to 20–80 °C (`CURVE_FLOW_C_MIN/MAX`). | planned |
| DIA-052 | **It moves with the house.** Recomputed once a day from the current learned factors. The shown value only changes when a point moves by at least 1 K (`CURVE_SUGGESTION_HYSTERESIS_K`), so it does not flicker; changes of at least 2 K at a point go to the logbook with the cause (which room, which factor). Until the critical room has a learned factor, its modelled demand is used and confidence is *low*. | planned |
| DIA-053 | **Visible.** House sensor *Suggested heating curve* (flow at the cold point) with attributes: both points with outdoor temperature, flow and critical room; the current curve at the same points (learned, DIA-014, or entered, MDL-019) and the difference in K; `confidence` (*high* when all rooms are learned and the learned curve is *high*, *medium* when the critical rooms are learned, else *low*); `rooms_not_included` with reason; `outside_share_pct` (MDL-009 and rooms without thermostats). | planned |
| DIA-054 | **Never lower than safe.** If any room is *undersized* by operation (DIA-015) or reaches its setpoint only at 100 % in the cold, the suggestion is never below the current curve at that point, and the sensor says why (`hold_reason`). If the share outside Thermogeist is above 0 %, the docs and the attribute say that those rooms (e.g. a bathroom with floor heating) may be the real critical room and must be checked by the user. | planned |
| DIA-055 | **Suggestion only, never an actuator.** Thermogeist never writes to the heat generator, offers no service or entity to set the curve, and neither the controller nor the feed-forward nor any rule uses the suggested curve; they keep using the measured flow or the entered curve (MDL-007). The docs explain how to apply it by hand: lower in steps of at most 2 K, wait at least a week with cold days, watch the critical room. | planned |
| DIA-056 | **Check by operation.** After the user lowered the curve, the suggestion is confirmed when in cold hours (outdoor below 5 °C) the critical room keeps its setpoint with its valve below 95 %; if it does not (DIA-015), the suggestion rises again for the next computation. | planned |

## Distinguishing causes

| ID | Data | Probable cause | Status |
|---|---|---|---|
| DIA-020 | Valve 100 %, room cold, other rooms fine | presetting too closed, hydraulics | planned |
| DIA-021 | Valve 100 %, pipe stays cold (calibration probe) | air, stuck valve pin, TRV not opening | planned |
| DIA-022 | One room needs a lot, others little | uneven distribution | planned |
| DIA-023 | Statically fine, empirically too small | wrong input, radiator covered, presetting too closed (`cause: input_or_hydraulics`) | implemented |
| DIA-024 | **Lost calibration, reported by the device.** Profiles name the entity and the values that mean "not calibrated" (role `calibration_status` with `uncalibrated`: Sonoff TRVZB `closing_steps` 0, Bosch BTH-RA `valve_adapt_status` none, ready_to_calibrate, error); the code only compares, numbers by value and text without case. The values are a field *Values for "not calibrated"* in the thermostat dialog (section *More*, comma-separated), pre-filled from the profile when the calibration status entity was found, changeable and clearable (empty = no check), and enterable for thermostats without a profile; values without a calibration status entity are rejected. Thermostats saved before the field existed use the profile's values, and their entity is found by the profile's expose on the device. A value that lasts 10 minutes (`CALIBRATION_LOST_AFTER`: a calibration passes through these values in about a minute) raises a repair issue per thermostat with the hint to recalibrate, writes a logbook entry and shows the thermostat's valve position as unknown: the device keeps reporting the written values while its valve stays where the motor left it, usually fully open in the mounting position. Once a calibrated value comes, the issue disappears at once, with a logbook entry. Field finding: a Sonoff TRVZB lost its calibration after a firmware update; all night it reported 7 % while its valve stayed fully open, and it accepted every write. | implemented |
| DIA-025 | Lost calibration without a device report: the thermostat itself reports heating (`hvac_action: heating`, reported or derived valve clearly open) for at least an hour, the flow is well above the room, no window is open, but the room temperature does not rise → thermostat not opening (stuck pin). Thresholds to be derived from field data; false alarms to rule out: radiator too small in severe cold, airing without contact, very slow rooms. | planned |

## Valve that does not close

A valve at 0 % can still let water through: dirt on the valve seat, a stiff valve pin, or a
thermostat that does not press hard enough at its closing stop (field finding Büro: valve at
0 % for a day, radiator warm to the touch, room 1.4 K above its target; the TRV's own sensor read
1.7–2.6 K above the room sensor). The estimated radiator output (MDL-013) counts 0 W below the
opening point, so such heat appears nowhere, and learning (LRN-031) would conclude that the room
needs less than it does. From the room temperature alone, a leaking valve looks the same as
other heat (computers, a wood stove, sun, a warm neighbouring room). So a suspicion is only a
hint, and a check the user starts tells the two apart. Thermostats are not exercised on a
schedule for this.

| ID | Requirement | Status |
|---|---|---|
| DIA-060 | **Suspicion.** An hour counts as "warm while closed" when for at least 90 % of its minutes every thermostat of the room was at or below the opening point (10 %, CTL-036; reported position, else the planned one), the room was more than 0.5 K above the end of the dead band (the same margin from which CTL-037 lets the valve close below the minimum opening), the room did not cool (change over the hour at least −0.1 K), the flow was at least 10 K above the room (`CLOSED_VALVE_FLOW_MARGIN_K`, so there was hot water at the valve), no window was open and no window event happened (RUL-010), and heat from devices (MDL-044) covered less than 25 % of the modelled demand. The suspicion is active after 4 such hours within 24 h (`CLOSED_VALVE_SUSPECT_HOURS`) and clears after 24 h without one. | planned |
| DIA-061 | **Visible as a hint.** Room binary sensor *Valve possibly not closing* (diagnostic) with attributes `hours_24h`, `mean_above_target_k`, `flow_margin_k`, `heat_from_devices_w`. An active suspicion raises a repair issue of severity warning: "Büro stays warm although its valve is closed. Either the valve does not close tightly, or the heat comes from elsewhere (devices, a stove, sun, a neighbouring room). Check the valve to find out." The issue offers the check (DIA-062) and disappears with the suspicion. After a check with result `ok` (DIA-064) no new suspicion is raised for that room for 14 days (`CLOSED_VALVE_QUIET_DAYS`): its heat then has another source, and a reminder every day would only annoy. | planned |
| DIA-062 | **Check on request.** Button *Check valve* on the room, available at any time, not only during a suspicion. It starts only when the heating is running (flow at least 10 K above the room), no window is open, the room's reason is `setpoint`, the outdoor temperature is below 15 °C, and at least one thermostat of the room has its valve set by Thermogeist (valve-based strategy). Otherwise it does not start, and the reason says why (`valve_check_blocked`, e.g. "Valve check not possible: heating not running"). | planned |
| DIA-063 | **Procedure.** All valve-based thermostats of the room go to 0 % for 3 h (`VALVE_CHECK_DURATION`, long enough for a clear drop in a room with a time constant of about two days, MDL-014). The minimum opening does not apply, as with central stop. Reason `valve_check_running` with the remaining time. The room's target and the frost protection (RUL-015) stay. The check ends early with result `ok` as soon as the room is 1.5 K below its start temperature (it clearly cools); a window opening, a change of the room target, central stop or a restart of Home Assistant abort it (`aborted`). Control continues normally afterwards, without a rate limit from the closed position (like after a window, RUL-010). Hours of the check never count for learning (LRN-030 already requires reason `setpoint`). | planned |
| DIA-064 | **Result.** The room model (MDL-014) predicts how far the room should cool in that time with no radiator heat, including heat from devices (MDL-044) and the outdoor temperature. Observed drop ≥ 40 % of the predicted drop → `ok`; ≤ 15 % or the room got warmer → `not_closing`; between → `unclear`. The wide middle band leaves room for an uncertain heat capacity and for heat from neighbouring rooms; the thresholds are to be fitted with field data. | planned |
| DIA-065 | **Visible.** Room sensor *Valve check* (diagnostic, enum `never`, `running`, `ok`, `unclear`, `not_closing`, `aborted`) with attributes `checked_at`, `start_temperature_c`, `predicted_drop_k`, `observed_drop_k`, `flow_c`, `heat_from_devices_w`. `ok`: the issue closes, with the hint that the heat comes from elsewhere and that devices can be entered as heat sources (MDL-040). `unclear`: a hint to repeat the check at a quieter time (night, no devices running). `not_closing`: a repair issue "The valve in Büro probably does not close tightly", with the steps in this order: feel the radiator at the top while the valve is at 0 %; recalibrate the thermostat (its calibration trigger if the profile has one, DIA-024); check that the valve pin moves freely; if it still stays warm, have the valve insert checked by an installer. That issue disappears after a later check with result `ok`. | planned |
| DIA-066 | **Scope.** Works for every thermostat whose valve Thermogeist sets (Sonoff TRVZB, TRV-ZBT, Bosch BTH-RA, generic valve-based). Not for the setpoint strategy (ACT-054: the device decides) and not for heaters (ACT-060). In a room with several thermostats all close together, and the result names the room, not a single valve. | planned |
| DIA-067 | **Calibration clearly shorter.** For thermostats whose profile names a calibration result (Sonoff TRVZB: `closing_steps`, the motor travel learned at calibration), Thermogeist keeps the last plausible value per thermostat. A new calibration with a value below 60 % of it (`CALIBRATION_TRAVEL_DROP`) counts as suspect: the motor found its closing stop much too early and probably does not press the pin shut. It raises a repair issue of severity warning per thermostat ("The thermostat in Büro calibrated with a much shorter travel (62 instead of 424 steps). It probably no longer closes the valve. Free the valve pin and recalibrate."), writes a logbook entry and starts the suspicion of DIA-061 for the room at once. The issue disappears when a later calibration is plausible again, and the suspect value never becomes the reference. Field finding: a manual recalibration in Büro ended at 62 steps instead of 424; other recalibrations of the same devices differed by less than 5 %. | planned |

## Hydraulic balancing (staged)

| ID | Stage | Status |
|---|---|---|
| DIA-030 | Stage 1: identify the critical room, relative suggestions for presettings, applied manually. Refers to professional balancing (procedure B). | planned |
| DIA-031 | Stage 2: automatic limit on maximum opening during heat-up so all rooms arrive at the same time. | planned |
| DIA-032 | Stage 3: continuous dynamic balancing via a slow house loop (days). Only after stages 1 and 2 have proven themselves. | planned |
| DIA-033 | Stages 2 and 3 require a hydraulic network in the simulator (pump, pipes, valves). | planned |
