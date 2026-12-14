# Open questions

## Product name

Decided: **Thermogeist**, domain `thermogeist`. Tagline idea: "From poltergeist to thermogeist".
No GitHub repositories with this name were found on 2026-11-20.

Quick check by the owner (2026-11-23): nothing found. No professional trademark search: a free,
non-commercial project. Check again before the beta, because a rename is cheap now and a break
for every user afterwards:
- trademark registers (DPMA, TMview/EUIPO) for "Thermogeist", classes 9, 11, 42
- HACS default repository list and HA brands repository (a second domain `thermogeist`)
- a web search for a product of that name (heating, app, thermostat)

Should a rename ever be needed, it affects: folder under `custom_components/`, `DOMAIN` in
`const.py`, `manifest.json`, `hacs.json`, `pyproject.toml`, imports in tests,
`scripts/build_zip.sh`, release workflow, README files, docs.

## Design outdoor temperature by location (MDL-018)

Need a table that may be redistributed under MIT. The DIN/TS 12831-1 postcode table is DIN
content. Candidate: compute values from open DWD climate data with the method of the standard.

## Logo

Decided: thermostat with visor (see `spec/brand.md`). Open: outline the wordmark text (BRD-005).

## Device checklist (before finalising adapters)

Test setup: pipe probe (e.g. SNZB-02LD) on the flow pipe at the valve, values in InfluxDB.

| Question | Sonoff TRVZB | Bosch BTH-RA |
|---|---|---|
| Does the device hold a set valve position for hours? | open | open (overnight test at 39 % without result) |
| Where does flow start, how much does it scatter over days and after recalibration? | open | 10–20 % observed |
| Difference when approaching from above vs. below (backlash)? | open | open |
| How fast does the device report a turn of the knob? | open | open |
| When is an external temperature considered stale? | open | 30 min (per Z2M docs) |
| Battery drain with frequent position commands? | open | open |
| In which `operating_mode` does writing `pi_heating_demand` take effect? | – | open |

## Controller findings from the simulator (M3)

- The Bosch HT II scatter of the opening point (10–20 %) is not modelled yet; the simulator uses
  a fixed 10 %. Add scatter and backlash (TST-011) before tuning further.
- Oversized radiators (guest bathroom) cycle between about 12 % and 40 % a few times a day with
  the heat-pump profile. Check on the real device whether this is acceptable.

## Control mode (M4) – to verify on real devices

- Bosch BTH-RA: answered in the field – it keeps a written `pi_heating_demand` for 15 minutes,
  then its own regulation takes over. Confirmed every 10 minutes since ACT-047.
- Sonoff TRVZB: in daily field use since November 2026 (several rooms, valve strategy); findings
  are in ACT-102, ACT-104 and DIA-024. Sonoff TRV-ZBT: implemented through the same roles, not
  yet tested on a real device.
- Bosch Smart Home radiator thermostats (HT I, via the Bosch SHC integration): the reported
  valve position (`valvetappet`) changes on average every 30–90 minutes, with gaps of up to
  7 hours; the valve visibly moves long before the report. Nothing on the device (e.g. silent
  mode) triggers an earlier report. Estimated output (MDL-013) and the sizing operation check
  (DIA-015) are therefore rough in such rooms; no workaround, documented as a limit (OVR-006).
- Override duration options (OVR-010) follow with schedules; until then an override lasts until
  the next change (OVR-003).

## Open domain questions

- Valve that does not close (DIA-060 to DIA-066): the result bands (40 % / 15 % of the predicted drop), the 4 suspect hours in 24 h and the 3 h check duration are first guesses. Fit them with field data: Büro after its recalibration (2026-11-27), rooms with computers (PyM) and the wood stove (Esszimmer) as cases that must not end in `not_closing`. Also open: whether a TRVZB re-references its position at the closing stop, and whether a weak closing stop shows in `valve_closing_limit_voltage`. Field data 2026-11-21 to 2026-12-07: the user recalibrates TRVZBs by hand whenever a valve stops closing (PyM 7 times in two weeks, Büro 5, Roy 4), the valve body seals with a manual cap, and the room recalibrated most often also moves its motor most often (PyM about 45 movements a day, Alex about 8; Esszimmer, 35 a day and one calibration, does not fit). The limit voltages change with each calibration and stay constant in between, except PyM twice (2026-11-27, 2026-12-02) without a calibration; the motor running voltage shows no trend between calibrations, so what drifts is not visible in the reported values. Unclear whether fewer, larger valve moves (dead band, CTL rate limit) reduce the drift and the self-recalibrations, and whether `idle_steps` (Büro 52 → 20 with the 62-step calibration) is the free travel before the pin.
- Thresholds for "significant jump" in the learning state (LRN-011).
- Default minimum opening in the heat-pump profile: 10 % above the opening point (CTL-026), 20 %
  for a typical valve, since the valve characteristic of CTL-036 (40 % gave nearly the full
  output). Field experience with the Bosch HT II: flow is not guaranteed at 20 %, likely at 25 %,
  safe at 30 %; such houses may need a larger distance or an entered opening point until CTL-023
  measures it per thermostat. Whether 2 % (`DEAD_ZONE_REOPEN_PCT`, CTL-025) is enough against
  switching between 0 and the opening point: check the motor runs per day in the field.
- Default *valve flow at 20 %* (CTL-036): 30 % is a middle value between a valve whose flow follows
  its stroke (11 %) and one field finding with Sonoff TRVZB (about 50 %). Collect values from
  other valves and thermostats; LRN-003 is to learn it from the heat generator's heat.
- Whether the heating curve is needed as an input at all when a flow sensor exists.
- Suggested heating curve (DIA-050 to DIA-056): whether to also express it in the terms heat generators use (slope and level/parallel shift), which differ by manufacturer; whether a setpoint schedule (RUL-011) should use the highest setpoint of the day instead of the current one; whether 80 % reserve and the mild point at 10 °C fit heat pumps and boilers alike.
