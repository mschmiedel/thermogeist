# SPDX-License-Identifier: MIT
"""Runtime state of one house: stored settings, central mode, room decisions and plans.

This is HA glue: it collects inputs from Home Assistant, asks the core for decisions and
tells the entities to refresh. The decisions themselves are made in ``core``.
"""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from datetime import datetime, timedelta
from typing import Any

from homeassistant.const import STATE_UNAVAILABLE, STATE_UNKNOWN
from homeassistant.core import CALLBACK_TYPE, Event, EventStateChangedData, HomeAssistant, callback
from homeassistant.helpers import issue_registry as ir
from homeassistant.helpers.dispatcher import async_dispatcher_send
from homeassistant.helpers.event import (
    async_call_later,
    async_track_state_change_event,
    async_track_time_interval,
)
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util

from .automations import AutomationWatcher
from .calibration import CalibrationManager
from .child_lock import ChildLockManager
from .const import DOCS_URL, DOMAIN, ROOM_SETPOINT_DEFAULT_C, STORAGE_VERSION
from .control import ControlManager
from .core.actuator import (
    DeviceProfile,
    Kind,
    Role,
    Thermostat,
    derived_valve_pct,
    derives_valve,
    hardware_key,
)
from .core.controller import (
    ControllerInputs,
    ControllerResult,
    ControllerSettings,
    Limit,
    RoomController,
    feed_forward_pct,
)
from .core.decisions import (
    HOLDING_A_TARGET,
    Decision,
    Override,
    OverrideSource,
    Plan,
    ReasonCode,
    RoomInputs,
    decide_room,
    is_closed_for_window,
    room_plan,
    window_may_move_device,
)
from .core.estimation import ShareResult, floor_area_not_in_rooms_m2, room_shares
from .core.heat import (
    current_demand_w,
    effective_factor_pct,
    heat_from_sources_w,
    net_demand_w,
    room_heat_loss_w_per_k,
)
from .core.heater import (
    EnergySource,
    Heater,
    HeaterReading,
    StageCycler,
    StagePlan,
    StageSource,
    current_stage,
    estimate_heaters_output,
    heater_fault,
    heater_feed_forward_pct,
    heater_key,
    parse_stage,
    stage_plan,
)
from .core.holiday import Holiday, HolidayKind, HolidayPhase
from .core.house import FROST_PROTECTION_SETPOINT_C, CentralMode, HeatingType, House
from .core.learning import (
    LOGBOOK_CHANGE_PCT,
    QUIET_MAX_OUTDOOR_C,
    LearnedDemand,
    Observation,
    QuietHourCollector,
    Sample,
    is_night,
    learned_demand,
    recent,
)
from .core.output import (
    HouseBalance,
    OutputEstimate,
    RadiatorInput,
    RoomBalanceInput,
    ValveSource,
    estimate_room_output,
    house_balance,
    room_opening_point_pct,
)
from .core.profiles import (
    WINDOW_SETTINGS,
    ControlSetting,
    EffectiveSetting,
    effective_settings,
    is_valid_override,
)
from .core.radiator import time_constant_h, usable_spread_k
from .core.room import Room
from .core.sizing import (
    ConfiguredCurve,
    CurveHour,
    HeatingCurve,
    HourCollector,
    HourResult,
    Sizing,
    SizingInputs,
    SizingResult,
    all_heavily_oversized,
    assess,
    fit_heating_curve,
    full_open_hours_in_window,
    fully_open_in_cold,
    recent_hours,
    with_house_cause,
)
from .core.smoothing import HEAT_SOURCE_WINDOW, MovingAverage, plausible_flow
from .core.time_provider import SystemTimeProvider, TimeProvider
from .core.valve import (
    TYPICAL_OPENING_POINT_PCT,
    VALVE_CHARACTERISTIC_VERSION,
    dead_zone,
    minimum_opening_pct,
    position_for_opening_point,
)
from .firmware import FirmwareManager

REEVALUATE_EVERY = timedelta(minutes=1)
PLAN_EVERY = timedelta(seconds=55)
# ACT-045: devices need a moment after a restart before Thermogeist writes to them.
STARTUP_HOLD = timedelta(seconds=90)
WINDOW_RECHECK_MARGIN_S = 1
CONTROLLER_SAVE_DELAY_S = 60
# OVR-003: a value this close to the planned target is the plan itself (setpoints step 0.5 K).
SAME_TARGET_K = 0.05
# CTL-026: marks stored overrides whose minimum opening is already a distance.
MIN_OPENING_RELATIVE_KEY = "min_opening_relative"


def update_signal(entry_id: str) -> str:
    """Dispatcher signal sent whenever anything of this house changed."""
    return f"{DOMAIN}_{entry_id}_updated"


@dataclass(slots=True)
class HeaterLive:
    """What a heater with stages does right now (ACT-063 to ACT-066)."""

    cycler: StageCycler = field(default_factory=StageCycler)
    plan: StagePlan | None = None
    desired_stage: int | None = None
    """ACT-063: the stage the cycle asks for now; written only in control mode."""
    stage: int | None = None
    stage_source: StageSource = StageSource.SWITCH
    switch_on: bool | None = None
    on_since: datetime | None = None
    off_since: datetime | None = None
    last_running_stage: int | None = None
    """ACT-067: without a setter, the heater runs on the stage it was last seen on."""
    fault: bool = False


@dataclass(slots=True)
class RoomState:
    """Live values of one room."""

    room: Room
    user_setpoint_c: float
    share_pct: float
    heat_loss_w_per_k: float | None
    temperature_valid_since: datetime | None = None
    temperature_unavailable_since: datetime | None = None
    """RUL-013: since when the room sensor has had no valid value."""
    current_temperature_c: float | None = None
    decision: Decision | None = None
    demand_w: float | None = None
    thermostat_ids: list[str] = field(default_factory=list)
    heater_ids: list[str] = field(default_factory=list)
    """ACT-060: a room has either thermostats or heaters."""
    controller: RoomController = field(default_factory=RoomController)
    plan: ControllerResult | None = None
    """Planned valve position (observe mode, ACT-014)."""
    rated_output_w: float | None = None
    """Sum of the known radiator outputs of this room, None if none is known."""
    feed_forward_missing: list[str] = field(default_factory=list)
    """Inputs the feed-forward is waiting for (CTL-035)."""
    reason_since: datetime | None = None
    """When the current reason code started (RSN-002)."""
    plan_at: datetime | None = None
    plan_code: ReasonCode | None = None
    source_averages: dict[str, MovingAverage] = field(default_factory=dict)
    """MDL-040: power of each heat source, averaged over 10 minutes."""
    source_factors: dict[str, float] = field(default_factory=dict)
    """MDL-049: factor in use per heat source (from its factor entity or the fixed value)."""
    heat_from_sources_w: float | None = None
    """MDL-044: heat the devices release into the room (after factors), None without sources."""
    sizing: SizingResult | None = None
    """DIA-012: radiator size, None for rooms without thermostats."""
    full_open_hours: list[datetime] = field(default_factory=list)
    """DIA-015: hours of the last 7 days with the valve fully open in the cold."""
    learn_collector: QuietHourCollector = field(default_factory=QuietHourCollector)
    learn_observations: list[Observation] = field(default_factory=list)
    """LRN-031: quiet hours of the last 21 days."""
    learned: LearnedDemand | None = None
    """LRN-032: what the room really needs, as a factor of the modelled demand."""
    learned_logged_pct: float | None = None
    """LRN-034: factor last written to the logbook."""
    target_plan: Plan | None = None
    """RUL-060: base and layers at the last evaluation, before overrides and rules."""
    override: Override | None = None
    """OVR-003: a value set by hand, until the next change."""
    override_signature: str | None = None
    """OVR-003: the plan when the override was set; None: take the next one."""

    @property
    def has_actuators(self) -> bool:
        """Thermostats or heaters: something Thermogeist can plan for."""
        return bool(self.thermostat_ids or self.heater_ids)


class HouseRuntime:
    """Everything that changes while Home Assistant runs."""

    def __init__(
        self,
        hass: HomeAssistant,
        entry_id: str,
        house: House,
        rooms: dict[str, Room],
        thermostats: dict[str, Thermostat] | None = None,
        clock: TimeProvider | None = None,
        profiles: list[DeviceProfile] | None = None,
        heaters: dict[str, Heater] | None = None,
    ) -> None:
        self._hass = hass
        self._entry_id = entry_id
        self.entry_id = entry_id
        self._store: Store[dict[str, Any]] = Store(hass, STORAGE_VERSION, f"{DOMAIN}.{entry_id}")
        self._clock = clock or SystemTimeProvider()
        self._unsubscribe: list[CALLBACK_TYPE] = []
        self.automations = AutomationWatcher(hass)
        self.house_device_id: str | None = None
        self.created_unique_ids: set[str] = set()
        """HAI-017: entities created in this setup; the rest is removed after setup."""
        self._started = False
        self.central_mode_loaded = False
        """RUL-003: the mode came from the own storage; False once after updating to it."""
        self.house = house
        self.central_mode = CentralMode.AUTO
        self.holiday_until: datetime | None = None
        self.holiday_kind = HolidayKind.SHIFT
        """RUL-059: lower every room, or set all to the holiday temperature."""
        self.correction_k = 0.0
        """RUL-062: the house correction, e.g. from a weather automation."""
        """RUL-050: end of the holiday; None means no end."""
        self._holiday_phase: HolidayPhase | None = None
        self.overrides: dict[ControlSetting, float] = {}
        self.room_overrides: dict[str, dict[ControlSetting, float]] = {}
        """RUL-014: window delays set on a room."""
        self.shares: ShareResult = room_shares(house, rooms)
        self.floor_area_not_in_rooms_m2 = floor_area_not_in_rooms_m2(house, rooms)
        self.rooms: dict[str, RoomState] = {
            room_id: RoomState(
                room=room,
                user_setpoint_c=ROOM_SETPOINT_DEFAULT_C,
                share_pct=self.shares.shares_pct.get(room_id, 0.0),
                heat_loss_w_per_k=room_heat_loss_w_per_k(
                    house, room, self.shares.shares_pct.get(room_id, 0.0)
                ),
            )
            for room_id, room in rooms.items()
        }
        self.thermostats: dict[str, Thermostat] = thermostats or {}
        for thermostat_id, thermostat in self.thermostats.items():
            if thermostat.room_id in self.rooms:
                self.rooms[thermostat.room_id].thermostat_ids.append(thermostat_id)
        self.heaters: dict[str, Heater] = heaters or {}
        self.heater_live: dict[str, HeaterLive] = {hid: HeaterLive() for hid in self.heaters}
        for heater_id, heater in self.heaters.items():
            if heater.room_id in self.rooms:
                self.rooms[heater.room_id].heater_ids.append(heater_id)
        for state in self.rooms.values():
            outputs = [
                self.thermostats[t].rated_output_w
                for t in state.thermostat_ids
                if self.thermostats[t].rated_output_w
            ]
            state.rated_output_w = sum(outputs) if outputs else None
        self.started_at: datetime | None = None
        self.docs_url = DOCS_URL
        self.control = ControlManager(hass, self, profiles or [])
        self.child_lock = ChildLockManager(hass, self)
        self.calibration = CalibrationManager(hass, self, profiles or [])
        self.firmware = FirmwareManager(hass, self, profiles or [])
        self._flow_average = MovingAverage()
        self.flow_used_c: float | None = None
        self._return_average = MovingAverage()
        self.return_used_c: float | None = None
        self.spread_used_k: float | None = None
        self._hour_collector = HourCollector()
        self.curve_hours: list[CurveHour] = []
        """DIA-014: hours while heating ran, last 60 days."""
        self.heating_curve: HeatingCurve | None = None

    # ----- lifecycle -------------------------------------------------------------------------

    async def async_load(self) -> None:
        stored = await self._store.async_load() or {}
        self.overrides = {
            ControlSetting(key): float(value)
            for key, value in stored.get("overrides", {}).items()
            if key in {setting.value for setting in ControlSetting}
        }
        minimum = self.overrides.get(ControlSetting.MIN_VALVE_OPENING)
        if minimum is not None and not stored.get(MIN_OPENING_RELATIVE_KEY):
            # CTL-026: stored as an absolute position before; now a distance above the
            # opening point. Same behaviour for valves with the typical opening point.
            self.overrides[ControlSetting.MIN_VALVE_OPENING] = max(
                0.0, minimum - TYPICAL_OPENING_POINT_PCT
            )
        known = {setting.value for setting in WINDOW_SETTINGS}
        self.room_overrides = {
            room_id: {ControlSetting(k): float(v) for k, v in values.items() if k in known}
            for room_id, values in stored.get("room_overrides", {}).items()
            if room_id in self.rooms
        }
        if saved_at := stored.get("saved_at"):
            saved = datetime.fromisoformat(saved_at)
            hardware = stored.get("controller_hardware", {})
            for room_id, snapshot in stored.get("controller", {}).items():
                if room_id not in self.rooms:
                    continue
                if room_id in hardware and hardware[room_id] != self._hardware_key(room_id):
                    # CTL-045: other valves; start fresh from the heat demand.
                    continue
                self.rooms[room_id].controller.restore(snapshot, saved, self._clock.now())
        holiday = stored.get("holiday", {})
        if until := holiday.get("until"):
            self.holiday_until = datetime.fromisoformat(until)
        self.holiday_kind = HolidayKind(holiday.get("kind", HolidayKind.SHIFT))
        self.correction_k = float(stored.get("correction_k", 0.0))
        for room_id, value in holiday.get("manual", {}).items():
            # OVR-003: room overrides of the holiday from before become overrides.
            if room_id in self.rooms:
                self.rooms[room_id].override = Override(float(value), OverrideSource.DEVICE)
        for room_id, saved in stored.get("manual_overrides", {}).items():
            if room_id in self.rooms:
                state = self.rooms[room_id]
                state.override = Override(float(saved["value"]), OverrideSource(saved["source"]))
                state.override_signature = saved.get("signature")
        for room_id, setpoint in stored.get("setpoints", {}).items():
            if room_id in self.rooms:
                self.rooms[room_id].user_setpoint_c = float(setpoint)
        self._load_sizing(stored.get("sizing", {}))
        for state in self.rooms.values():
            state.learned = learned_demand([], self._clock.now())
        self._load_learning(stored.get("learning", {}))
        self.control.load(stored)
        self.child_lock.load(stored)
        if (mode := stored.get("central_mode")) in set(CentralMode):
            self.central_mode = CentralMode(mode)
            self.central_mode_loaded = True
        self._plan_rooms()

    @callback
    def _plan_rooms(self) -> None:
        """OVR-012: base and layers are known before start-up; entities show them right away."""
        holiday = self.holiday()
        now = self._clock.now()
        for state in self.rooms.values():
            state.target_plan = room_plan(
                RoomInputs(
                    user_setpoint_c=state.user_setpoint_c,
                    central_mode=self.central_mode,
                    temperature_valid_since=None,
                    holiday=holiday,
                    correction_k=self.correction_k,
                ),
                now,
            )

    def _load_sizing(self, stored: dict[str, Any]) -> None:
        now = self._clock.now()
        self.curve_hours = recent_hours(
            (
                CurveHour(datetime.fromisoformat(hour), float(outdoor), float(flow))
                for hour, outdoor, flow in stored.get("curve", [])
            ),
            now,
        )
        self.heating_curve = fit_heating_curve(self.curve_hours)
        for room_id, hours in stored.get("full_open", {}).items():
            if room_id in self.rooms:
                self.rooms[room_id].full_open_hours = full_open_hours_in_window(
                    (datetime.fromisoformat(h) for h in hours), now
                )

    @callback
    def async_start(self) -> None:
        # Plans are only computed from here on: before, room temperatures are not read yet and
        # the controller would start from a false safe state (seen when restoring central mode).
        self._started = True
        now = self._clock.now()
        self.started_at = now
        for state in self.rooms.values():
            self._read_temperature(state, now, initial=True)
            self._sample_sources(state, now)
        watched = [s.room.temperature_entity for s in self.rooms.values()]
        watched += [w for s in self.rooms.values() for w in s.room.window_entities]
        watched.append(self.house.outdoor_temperature_entity)
        if self.house.flow_temperature_entity:
            watched.append(self.house.flow_temperature_entity)
        if self.house.return_temperature_entity:
            watched.append(self.house.return_temperature_entity)
        for heater in self.heaters.values():
            watched += [e for e in (heater.switch_entity, heater.stage_sensor) if e]
        self._unsubscribe.append(
            async_track_state_change_event(self._hass, watched, self._on_state_change)
        )
        self._unsubscribe.append(
            async_track_time_interval(self._hass, self._on_interval, REEVALUATE_EVERY)
        )
        self._unsubscribe.append(self.automations.async_start())
        self._unsubscribe += self.control.async_start()
        self._unsubscribe += self.child_lock.async_start()
        self._unsubscribe += self.calibration.async_start()
        self._unsubscribe += self.firmware.async_start()
        self._unsubscribe.append(
            async_call_later(self._hass, STARTUP_HOLD.total_seconds() + 1, self._on_delayed)
        )
        # Devices of thermostats that were removed while controlled get their settings back.
        for orphan in [
            tid
            for tid in self.control.restore
            if tid not in self.thermostats and tid not in self.heaters
        ]:
            self._hass.async_create_task(self.control.async_restore_orphan(orphan))
        self._reevaluate()
        self._update_sizing()
        self._notify()

    @callback
    def async_stop(self) -> None:
        while self._unsubscribe:
            self._unsubscribe.pop()()

    async def async_flush(self) -> None:
        """Write the state now; a reload must not lose the last minutes (CTL-040, LRN-036)."""
        await self._save()

    async def async_remove(self) -> None:
        await self._store.async_remove()

    def now(self) -> datetime:
        return self._clock.now()

    def startup_hold(self) -> bool:
        return self.started_at is None or self.now() - self.started_at < STARTUP_HOLD

    @callback
    def reevaluate(self) -> None:
        self._reevaluate()

    @callback
    def notify(self) -> None:
        self._notify()

    @callback
    def _on_delayed(self, _now: datetime) -> None:
        """Delayed re-check (startup hold, window delay); must run in the event loop."""
        self._reevaluate()

    async def async_save(self) -> None:
        await self._save()

    # ----- settings --------------------------------------------------------------------------

    def settings(self) -> dict[ControlSetting, EffectiveSetting]:
        return effective_settings(self.house.heating_type, self.overrides)

    async def async_set_override(self, setting: ControlSetting, value: float) -> None:
        if not is_valid_override(setting, value):
            raise ValueError(f"{setting} out of range: {value}")
        before = self.valve_flow_at_20_pct()
        self.overrides[setting] = value
        self._restart_learning_if_valves_changed(before)
        await self._save()
        self._reevaluate()

    def window_setting(self, room_id: str, setting: ControlSetting) -> tuple[float, str]:
        """RUL-014: the room's own value, else the house value; with its source."""
        own = self.room_overrides.get(room_id, {}).get(setting)
        if own is not None:
            return own, "room"
        return self.settings()[setting].value, "house"

    async def async_set_room_override(
        self, room_id: str, setting: ControlSetting, value: float
    ) -> None:
        if not is_valid_override(setting, value):
            raise ValueError(f"{setting} out of range: {value}")
        self.room_overrides.setdefault(room_id, {})[setting] = value
        await self._save()
        self._reevaluate()

    async def async_reset_room_overrides(self, room_id: str) -> None:
        self.room_overrides.pop(room_id, None)
        await self._save()
        self._reevaluate()

    async def async_reset_overrides(self) -> None:
        before = self.valve_flow_at_20_pct()
        self.overrides.clear()
        self._restart_learning_if_valves_changed(before)
        await self._save()
        self._reevaluate()

    @callback
    def set_central_mode(self, mode: CentralMode, *, restored: bool = False) -> None:
        """RUL-003; RUL-050: an end in the past means no end. Overrides end by OVR-003."""
        started = not restored and mode is not self.central_mode and mode is CentralMode.HOLIDAY
        if not restored and mode is not self.central_mode:
            until = self.holiday_until
            if mode is CentralMode.HOLIDAY and until is not None and until <= self._clock.now():
                self.holiday_until = None  # an end in the past means: no end
            self._holiday_phase = None
        if mode is not self.central_mode:
            self.central_mode = mode
            self._save_later()
        if not self._started:
            self._plan_rooms()
        if started:
            self._log_holiday_start()
        self._reevaluate()

    @callback
    def _log_holiday_start(self) -> None:
        """RUL-050: one house logbook entry that says what the holiday does."""
        holiday = self.holiday()
        if holiday is None:
            return
        placeholders: dict[str, Any] = {"floor": f"{holiday.floor_c:g}"}
        if holiday.kind is HolidayKind.SET:
            key = "logbook_holiday_started_set"  # RUL-059
            placeholders["target"] = f"{holiday.target_c:g}"
        else:
            key = "logbook_holiday_started"
            placeholders["setback"] = f"{holiday.setback_k:g}"
        if holiday.until is None:
            key += "_no_end"
        else:
            placeholders["until"] = local_time(holiday.until)
            preheat_from = holiday.preheat_from()
            placeholders["preheat"] = local_time(preheat_from) if preheat_from else ""
        self._hass.async_create_task(
            self.control.async_logbook(self.house.name, key, **placeholders)
        )

    def holiday(self) -> Holiday | None:
        """RUL-050 to RUL-053: the effective holiday, None outside the holiday mode."""
        if self.central_mode is not CentralMode.HOLIDAY:
            return None
        settings = self.settings()
        return Holiday(
            until=self.holiday_until,
            setback_k=settings[ControlSetting.HOLIDAY_SETBACK].value,
            floor_c=settings[ControlSetting.HOLIDAY_FLOOR].value,
            preheat=timedelta(hours=settings[ControlSetting.HOLIDAY_PREHEAT].value),
            kind=self.holiday_kind,
            target_c=settings[ControlSetting.HOLIDAY_TARGET].value,
        )

    async def async_set_holiday_kind(self, kind: HolidayKind) -> None:
        """RUL-059."""
        self.holiday_kind = kind
        await self._save()
        self._reevaluate()

    async def async_set_correction(self, correction_k: float) -> None:
        """RUL-062: a changed correction ends overrides where it acts (OVR-003)."""
        self.correction_k = correction_k
        await self._save()
        self._reevaluate()

    def holiday_preheat_from(self) -> datetime | None:
        """RUL-053: when heating up starts; shown as soon as an end is set."""
        if self.holiday_until is None:
            return None
        hours = self.settings()[ControlSetting.HOLIDAY_PREHEAT].value
        return self.holiday_until - timedelta(hours=hours)

    def holiday_away(self) -> bool:
        """RUL-055: the holiday target applies (not heating up yet)."""
        holiday = self.holiday()
        return holiday is not None and holiday.phase(self._clock.now()) is HolidayPhase.AWAY

    async def async_set_holiday_until(self, until: datetime | None) -> None:
        self.holiday_until = until
        await self._save()
        self._reevaluate()

    async def async_set_manual_override(
        self, room_id: str, value_c: float, source: OverrideSource, where: str
    ) -> None:
        """OVR-003: a value set by hand; the planned value itself ends an override."""
        state = self.rooms[room_id]
        plan = state.target_plan
        if plan is not None and abs(value_c - plan.chain.target_c) < SAME_TARGET_K:
            if state.override is not None:
                await self._async_end_override(state, "logbook_override_back_to_plan")
            return
        state.override = Override(value_c, source)
        state.override_signature = plan.signature if plan else None
        until = plan.next_change if plan else None
        if until is None:
            await self.control.async_logbook(
                state.room.name, "logbook_override_set", setpoint=value_c, where=where
            )
        else:
            await self.control.async_logbook(
                state.room.name,
                "logbook_override_set_until",
                setpoint=value_c,
                where=where,
                until=local_time(until),
            )
        await self._save()
        self._reevaluate()

    async def async_set_base_from_automation(
        self, room_id: str, value_c: float, automation: str
    ) -> None:
        """OVR-013: automations change the base setpoint; the same value again changes nothing."""
        before = self.rooms[room_id].user_setpoint_c
        if abs(value_c - before) < SAME_TARGET_K:
            return
        await self.control.async_logbook(
            self.rooms[room_id].room.name,
            "logbook_base_set_by_automation",
            automation=automation,
            before=before,
            setpoint=value_c,
        )
        await self.async_set_room_setpoint(room_id, value_c)

    async def async_end_manual_override(self, room_id: str) -> None:
        """OVR-003: the button *End override*."""
        state = self.rooms[room_id]
        if state.override is not None:
            await self._async_end_override(state, "logbook_override_ended_by_hand")

    async def _async_end_override(self, state: RoomState, key: str) -> None:
        value = state.override.value_c if state.override else None
        state.override = None
        state.override_signature = None
        await self.control.async_logbook(state.room.name, key, setpoint=value)
        await self._save()
        self._reevaluate()

    @callback
    def _check_override(self, state: RoomState, plan: Plan) -> None:
        """OVR-003: the override ends as soon as base or plan differ from when it was set."""
        if state.override is None:
            return
        if state.override_signature is None:
            state.override_signature = plan.signature
            self._save_later()
            return
        if state.override_signature == plan.signature:
            return
        value = state.override.value_c
        state.override = None
        state.override_signature = None
        self._save_later()
        self._hass.async_create_task(
            self.control.async_logbook(
                state.room.name, "logbook_override_ended_change", setpoint=value
            )
        )

    @callback
    def _check_holiday(self) -> None:
        """RUL-053, RUL-054: log the heating up, and end the holiday at its end."""
        holiday = self.holiday()
        if holiday is None:
            self._holiday_phase = None
            return
        phase = holiday.phase(self._clock.now())
        if phase is HolidayPhase.OVER:
            self.central_mode = CentralMode.AUTO
            self.holiday_until = None
            self._holiday_phase = None
            self._save_later()
            self._hass.async_create_task(
                self.control.async_logbook(self.house.name, "logbook_holiday_ended")
            )
            return
        if phase is HolidayPhase.PREHEAT and self._holiday_phase is HolidayPhase.AWAY:
            self._hass.async_create_task(
                self.control.async_logbook(
                    self.house.name,
                    "logbook_holiday_preheat",
                    until=local_time(holiday.until) if holiday.until else "",
                )
            )
        self._holiday_phase = phase

    async def async_set_room_setpoint(self, room_id: str, setpoint_c: float) -> None:
        self.rooms[room_id].user_setpoint_c = setpoint_c
        await self._save()
        self._update_sizing()
        self._reevaluate()

    def outdoor_temperature_c(self) -> float | None:
        """MDL-008: a temperature sensor, or a weather entity's temperature attribute."""
        entity_id = self.house.outdoor_temperature_entity
        if entity_id.startswith("weather."):
            state = self._hass.states.get(entity_id)
            value = state.attributes.get("temperature") if state else None
            try:
                return float(value) if value is not None else None
            except TypeError, ValueError:
                return None
        return numeric_state(self._hass, entity_id)

    def flow_temperature_c(self) -> float | None:
        """Flow temperature as a 30-minute moving average of plausible values (CTL-038/039).

        MDL-019: without a flow sensor, the configured heating curve at the current outdoor
        temperature stands in.
        """
        if not self.house.flow_temperature_entity:
            curve = self.house.heating_curve
            outdoor = self.outdoor_temperature_c() if curve else None
            self.flow_used_c = (
                round(curve.flow_at(outdoor), 1) if curve and outdoor is not None else None
            )
            return self.flow_used_c
        now = self._clock.now()
        raw = numeric_state(self._hass, self.house.flow_temperature_entity)
        if plausible_flow(raw):
            assert raw is not None
            self._flow_average.add(now, raw)
        self.flow_used_c = self._flow_average.value(now)
        return self.flow_used_c

    def spread_k(self, flow_c: float | None) -> float | None:
        """MDL-019: measured system spread from the averaged flow and return, or None."""
        if not self.house.return_temperature_entity:
            return None
        now = self._clock.now()
        raw = numeric_state(self._hass, self.house.return_temperature_entity)
        if plausible_flow(raw):
            assert raw is not None
            self._return_average.add(now, raw)
        self.return_used_c = self._return_average.value(now)
        self.spread_used_k = usable_spread_k(flow_c, self.return_used_c)
        return self.spread_used_k

    def controller_settings(self) -> ControllerSettings:
        """House values for a valve with the typical opening point; rooms adapt them (CTL-026)."""
        values = self.settings()
        return ControllerSettings(
            min_opening_pct=minimum_opening_pct(
                TYPICAL_OPENING_POINT_PCT, self.min_opening_above_pct()
            ),
            dead_band_k=values[ControlSetting.DEAD_BAND].value,
            max_change_pct_per_30min=values[ControlSetting.MAX_VALVE_CHANGE].value,
        )

    def min_opening_above_pct(self) -> float:
        """CTL-026: the house setting, a distance above each valve's opening point."""
        return self.settings()[ControlSetting.MIN_VALVE_OPENING].value

    def thermostat_opening_point_pct(self, tid: str) -> float:
        point = self.thermostats[tid].opening_point_pct
        return TYPICAL_OPENING_POINT_PCT if point is None else point

    def thermostat_minimum_pct(self, tid: str) -> float:
        """CTL-026: this thermostat's own minimum opening."""
        return minimum_opening_pct(
            self.thermostat_opening_point_pct(tid), self.min_opening_above_pct()
        )

    def thermostat_position_pct(self, tid: str, room_pct: float) -> float:
        """CTL-024: the room's planned position translated to this thermostat's opening point."""
        state = self.rooms[self.thermostats[tid].room_id]
        position = position_for_opening_point(
            room_pct, self._room_opening_point_pct(state), self.thermostat_opening_point_pct(tid)
        )
        return float(round(position))

    def thermostat_write_pct(self, tid: str, room_pct: float, closed: bool) -> tuple[float, bool]:
        """CTL-025: what to write, with the dead zone below the opening point."""
        return dead_zone(
            self.thermostat_position_pct(tid, room_pct),
            self.thermostat_opening_point_pct(tid),
            closed,
        )

    # ----- evaluation ------------------------------------------------------------------------

    @callback
    def _on_state_change(self, event: Event[EventStateChangedData]) -> None:
        now = self._clock.now()
        new_state = event.data["new_state"]
        if new_state is not None:
            for room_id, state in self.rooms.items():
                if event.data["entity_id"] in state.room.window_entities:
                    # Check again once the window delays have passed (RUL-014).
                    for setting in WINDOW_SETTINGS:
                        delay = self.window_setting(room_id, setting)[0] + WINDOW_RECHECK_MARGIN_S
                        self._unsubscribe.append(
                            async_call_later(self._hass, delay, self._on_delayed)
                        )
        for state in self.rooms.values():
            if state.room.temperature_entity == event.data["entity_id"]:
                self._read_temperature(state, now)
        self._reevaluate()

    @callback
    def _on_interval(self, _now: datetime) -> None:
        now = self._clock.now()
        for state in self.rooms.values():
            self._read_temperature(state, now)
            self._sample_sources(state, now)
        self._reevaluate()
        self._sample_sizing(now)
        self._sample_learning(now)

    # ----- learning stage 1 (LRN-030 to LRN-037) ---------------------------------------------

    def _sample_learning(self, now: datetime) -> None:
        outdoor = self.outdoor_temperature_c()
        night = is_night(dt_util.as_local(now).hour)
        for room_id, state in self.rooms.items():
            if not state.has_actuators:
                continue
            estimate = self.estimated_output(room_id)
            radiators = estimate.output_w
            room_c = state.current_temperature_c
            demand = current_demand_w(state.heat_loss_w_per_k, room_c, outdoor)
            quiet = (
                state.decision is not None
                and state.decision.code in HOLDING_A_TARGET
                and outdoor is not None
                and outdoor < QUIET_MAX_OUTDOOR_C
                and self.flow_used_c is not None
                and radiators is not None
                and demand is not None
            )
            sample = Sample(
                quiet=quiet,
                room_c=room_c,
                target_c=state.decision.target_setpoint_c if state.decision else None,
                received_w=(
                    radiators + (state.heat_from_sources_w or 0.0)
                    if radiators is not None
                    else None
                ),
                demand_w=demand,
                night=night,
                heating=any((r.output_w or 0.0) > 0.0 for r in estimate.radiators),
            )
            observation = state.learn_collector.add(now, sample)
            if observation is not None:
                state.learn_observations = recent([*state.learn_observations, observation], now)
                self._update_learned(state, now)
                self._save_later()

    def _update_learned(self, state: RoomState, now: datetime) -> None:
        state.learned = learned_demand(state.learn_observations, now)
        factor = state.learned.factor
        if factor is None:
            return
        pct = round(factor * 100)
        logged = state.learned_logged_pct
        if logged is None or abs(pct - logged) > LOGBOOK_CHANGE_PCT:
            state.learned_logged_pct = pct
            self._hass.async_create_task(
                self.control.async_logbook(state.room.name, "logbook_learned_demand", percent=pct)
            )

    def valve_flow_at_20_pct(self) -> float:
        """CTL-036: the house setting for how quickly the valves open."""
        return self.settings()[ControlSetting.VALVE_FLOW_AT_20].value

    def learning_key(self, room_id: str) -> str:
        """LRN-036: observations belong to these inputs; other inputs start learning again."""
        state = self.rooms[room_id]
        heat_loss = state.heat_loss_w_per_k
        key = f"{round(heat_loss, 2) if heat_loss else None}|{self._hardware_key(room_id)}"
        if not state.heater_ids:
            # The radiator estimate behind every observation depends on the valve characteristic.
            key += f"|valve{VALVE_CHARACTERISTIC_VERSION}:{self.valve_flow_at_20_pct():g}"
            # CTL-024: entered opening points; thermostats without one keep older keys valid.
            points = sorted(
                f"{self.thermostats[t].device_id}={self.thermostats[t].opening_point_pct:g}"
                for t in state.thermostat_ids
                if self.thermostats[t].opening_point_pct is not None
            )
            if points:
                key += "|open:" + ",".join(points)
        return key

    def _room_opening_point_pct(self, state: RoomState) -> float:
        """CTL-024: the opening point the feed-forward uses for the room's common valve."""
        thermostats = [self.thermostats[t] for t in state.thermostat_ids]
        return room_opening_point_pct(
            [
                RadiatorInput(t.name, t.rated_output_w, None, None, t.opening_point_pct)
                for t in thermostats
            ]
        )

    def _restart_learning_if_valves_changed(self, before: float) -> None:
        """LRN-036: another valve characteristic invalidates the observations of valve rooms."""
        if self.valve_flow_at_20_pct() == before:
            return
        now = self._clock.now()
        for state in self.rooms.values():
            if state.heater_ids or not state.learn_observations:
                continue
            state.learn_observations = []
            state.learn_collector = QuietHourCollector()
            state.learned_logged_pct = None
            self._update_learned(state, now)

    async def async_reset_learning(self, room_id: str) -> None:
        """LRN-036: start learning again for one room."""
        state = self.rooms[room_id]
        state.learn_observations = []
        state.learn_collector = QuietHourCollector()
        state.learned_logged_pct = None
        self._update_learned(state, self._clock.now())
        await self._save()
        self._notify()

    def _load_learning(self, stored: dict[str, Any]) -> None:
        now = self._clock.now()
        for room_id, data in stored.items():
            if room_id not in self.rooms or data.get("key") != self.learning_key(room_id):
                continue
            state = self.rooms[room_id]
            state.learn_observations = recent(
                (
                    Observation(datetime.fromisoformat(hour), float(ratio), bool(night))
                    for hour, ratio, night in data.get("observations", [])
                ),
                now,
            )
            logged = data.get("logged_pct")
            state.learned_logged_pct = float(logged) if logged is not None else None
            state.learned = learned_demand(state.learn_observations, now)

    def _learned_factor(self, state: RoomState) -> float:
        """LRN-034: what the feed-forward multiplies the modelled demand with."""
        if state.learned is None:
            return 1.0
        night = is_night(dt_util.as_local(self._clock.now()).hour)
        return state.learned.factor_at(night) or 1.0

    # ----- radiator sizing (DIA-012 to DIA-015) -----------------------------------------------

    def _sample_sizing(self, now: datetime) -> None:
        outdoor = self.outdoor_temperature_c()
        raw_flow = (
            numeric_state(self._hass, self.house.flow_temperature_entity)
            if self.house.flow_temperature_entity
            else None
        )
        rooms = [
            s.current_temperature_c
            for s in self.rooms.values()
            if s.current_temperature_c is not None
        ]
        full_open = {
            room_id: fully_open_in_cold(
                self._sizing_valve_pct(room_id, state),
                state.current_temperature_c,
                state.decision.target_setpoint_c if state.decision else None,
                outdoor,
                state.decision is not None and state.decision.code in HOLDING_A_TARGET,
            )
            for room_id, state in self.rooms.items()
            if state.thermostat_ids
        }
        finished = self._hour_collector.add(
            now,
            outdoor,
            raw_flow if plausible_flow(raw_flow) else None,
            sum(rooms) / len(rooms) if rooms else None,
            full_open,
        )
        if finished is not None:
            self._close_hour(finished, now)

    def estimated_output(self, room_id: str) -> OutputEstimate:
        """MDL-013: what the room's radiators give right now (estimate)."""
        state = self.rooms[room_id]
        if state.heater_ids:
            return estimate_heaters_output(
                [
                    HeaterReading(
                        self.heaters[h], self.heater_live[h].stage, self.heater_live[h].fault
                    )
                    for h in state.heater_ids
                ],
                self.flow_used_c,
                state.current_temperature_c,
                self.spread_used_k,
            )
        controlled = self.control.is_enabled(room_id) and state.plan is not None
        radiators = []
        for tid in state.thermostat_ids:
            thermostat = self.thermostats[tid]
            valve, source = self.valve_position(tid)
            if valve is None and controlled and thermostat.kind is Kind.VALVE:
                assert state.plan is not None
                valve = self.thermostat_position_pct(tid, state.plan.output_pct)
                source = ValveSource.PLANNED
            radiators.append(
                RadiatorInput(
                    thermostat.name,
                    thermostat.rated_output_w,
                    valve,
                    source,
                    thermostat.opening_point_pct,
                )
            )
        return estimate_room_output(
            radiators,
            self.flow_used_c,
            state.current_temperature_c,
            self.spread_used_k,
            self.valve_flow_at_20_pct(),
        )

    def house_balance(self) -> HouseBalance:
        """MDL-052 to MDL-054: the rooms' sums, over the rooms with a radiator estimate."""
        return house_balance(
            [
                RoomBalanceInput(
                    state.room.name,
                    state.demand_w,
                    self.estimated_output(room_id).output_w if state.has_actuators else None,
                    state.heat_from_sources_w,
                )
                for room_id, state in self.rooms.items()
            ]
        )

    def valve_position(self, tid: str) -> tuple[float | None, ValveSource | None]:
        """Where a thermostat's valve is: reported, or derived (ACT-016); None if unknown.

        DIA-024: unknown while the thermostat is not calibrated; it shows our written values
        then, but the valve stays where the motor left it.
        """
        thermostat = self.thermostats[tid]
        if self.calibration.lost(tid):
            return None, None
        roles = thermostat.roles
        if (entity := roles.get(Role.VALVE_READ)) is not None:
            value = numeric_state(self._hass, entity)
            return value, ValveSource.REPORTED if value is not None else None
        if not derives_valve(roles):
            return None, None
        climate = self._hass.states.get(roles[Role.CLIMATE])
        value = derived_valve_pct(
            numeric_state(self._hass, roles[Role.VALVE_WRITE]),
            numeric_state(self._hass, roles[Role.VALVE_MIN]),
            closing_inverted=thermostat.valve_min_inverted,
            hvac_action=climate.attributes.get("hvac_action") if climate else None,
        )
        return value, ValveSource.DERIVED if value is not None else None

    def _sizing_valve_pct(self, room_id: str, state: RoomState) -> float | None:
        """DIA-015: the reported or derived valve, else the plan while Thermogeist controls."""
        values = [v for t in state.thermostat_ids if (v := self.valve_position(t)[0]) is not None]
        if values:
            return sum(values) / len(values)
        if self.control.is_enabled(room_id) and state.plan is not None:
            return state.plan.output_pct
        return None

    def _close_hour(self, finished: HourResult, now: datetime) -> None:
        if finished.curve_hour is not None:
            self.curve_hours.append(finished.curve_hour)
        self.curve_hours = recent_hours(self.curve_hours, now)
        self.heating_curve = fit_heating_curve(self.curve_hours)
        for room_id, state in self.rooms.items():
            if room_id in finished.full_open_rooms:
                state.full_open_hours.append(finished.hour)
            state.full_open_hours = full_open_hours_in_window(state.full_open_hours, now)
        self._update_sizing()
        self._save_later()
        self._notify()

    def flow_known(self) -> bool:
        """MDL-019: a flow sensor or a configured heating curve tells the flow temperature."""
        return (
            self.house.flow_temperature_entity is not None or self.house.heating_curve is not None
        )

    def design_curve(self) -> HeatingCurve | ConfiguredCurve | None:
        """DIA-014: the learned curve with a flow sensor, otherwise the configured one."""
        if self.house.flow_temperature_entity is not None:
            return self.heating_curve
        if self.house.heating_curve is not None:
            return ConfiguredCurve(self.house.heating_curve)
        return None

    def _update_sizing(self) -> None:
        heat_pump = self.house.heating_type is HeatingType.HEAT_PUMP
        for state in self.rooms.values():
            if not state.thermostat_ids:
                continue
            state.sizing = assess(
                SizingInputs(
                    heat_loss_w_per_k=state.heat_loss_w_per_k,
                    setpoint_c=state.user_setpoint_c,
                    design_outdoor_c=self.house.design_outdoor_temperature_c,
                    rated_output_w=state.rated_output_w,
                    has_flow_sensor=self.flow_known(),
                    curve=self.design_curve(),
                    spread_k=self.spread_used_k,
                    full_open_hours=len(state.full_open_hours),
                    heat_pump=heat_pump,
                )
            )
        results = [s.sizing for s in self.rooms.values() if s.sizing is not None]
        all_oversized = all_heavily_oversized(results)
        if all_oversized:
            for state in self.rooms.values():
                if state.sizing is not None:
                    state.sizing = with_house_cause(state.sizing)
        self._update_sizing_issues(all_oversized, heat_pump)

    def _update_sizing_issues(self, all_oversized: bool, heat_pump: bool) -> None:
        """DIA-013: actionable sizing results under Settings > Repairs."""
        for room_id, state in self.rooms.items():
            sizing = state.sizing.sizing if state.sizing else None
            self._set_issue(
                f"radiator_undersized_{room_id}",
                sizing is Sizing.UNDERSIZED,
                "radiator_undersized",
                {"room": state.room.name},
            )
            self._set_issue(
                f"radiator_oversized_{room_id}",
                sizing is Sizing.HEAVILY_OVERSIZED and not heat_pump,
                "radiator_oversized",
                {"room": state.room.name},
            )
        self._set_issue(
            "flow_higher_than_needed",
            all_oversized,
            "flow_higher_than_needed",
            {"house": self.house.name},
        )

    def _set_issue(
        self, issue_id: str, active: bool, key: str, placeholders: dict[str, str]
    ) -> None:
        if not active:
            ir.async_delete_issue(self._hass, DOMAIN, issue_id)
            return
        ir.async_create_issue(
            self._hass,
            DOMAIN,
            issue_id,
            is_fixable=False,
            severity=ir.IssueSeverity.WARNING,
            translation_key=key,
            translation_placeholders=placeholders,
            learn_more_url=f"{DOCS_URL}/en/faq/radiator_sizing.md",
        )

    def _sample_sources(self, state: RoomState, now: datetime) -> None:
        """MDL-040: one sample per minute; unavailable or negative readings count as 0 W."""
        if not state.room.heat_sources:
            return
        for source in state.room.heat_sources:
            average = state.source_averages.setdefault(
                source.entity_id, MovingAverage(HEAT_SOURCE_WINDOW)
            )
            average.add(now, max(0.0, numeric_state(self._hass, source.entity_id) or 0.0))
            entity_value = (
                numeric_state(self._hass, source.factor_entity) if source.factor_entity else None
            )
            state.source_factors[source.entity_id] = effective_factor_pct(
                entity_value, source.factor_pct
            )
        state.heat_from_sources_w = heat_from_sources_w(
            (state.source_averages[s.entity_id].value(now), state.source_factors[s.entity_id])
            for s in state.room.heat_sources
        )

    def _read_temperature(self, state: RoomState, now: datetime, *, initial: bool = False) -> None:
        ha_state = self._hass.states.get(state.room.temperature_entity)
        value = numeric_state(self._hass, state.room.temperature_entity)
        state.current_temperature_c = value
        if value is not None and ha_state is not None:
            state.temperature_valid_since = ha_state.last_reported
            state.temperature_unavailable_since = None
        else:
            if state.temperature_unavailable_since is None:
                # RUL-013: counted from the first time it is seen without a value, so a sensor
                # still starting up gets the full grace period.
                state.temperature_unavailable_since = now
            if initial:
                state.temperature_valid_since = now

    @callback
    def _reevaluate(self) -> None:
        if not self._started:
            # Before start-up the room temperatures are not read yet: deciding now would show a
            # false "sensor silent" in the logbook and start the controller from a false state.
            return
        outdoor = self.outdoor_temperature_c()
        flow = self.flow_temperature_c()
        spread = self.spread_k(flow)
        settings = self.controller_settings()
        self._sample_heaters()
        self._check_holiday()
        holiday = self.holiday()
        for room_id, state in self.rooms.items():
            before = state.decision
            previous = before.code if before else None
            guard_before = before is not None and "frost_guard" in before.params
            inputs = RoomInputs(
                user_setpoint_c=state.user_setpoint_c,
                central_mode=self.central_mode,
                temperature_valid_since=state.temperature_valid_since,
                temperature_unavailable_since=state.temperature_unavailable_since,
                window_open_since=self._window_open_since(state),
                startup_hold=self.startup_hold() and self.control.is_enabled(room_id),
                window_closed_since=self._window_closed_since(state),
                window_was_active=previous is ReasonCode.WINDOW_OPEN,
                window_open_after=timedelta(
                    seconds=self.window_setting(room_id, ControlSetting.WINDOW_CLOSE_AFTER)[0]
                ),
                window_resume_after=timedelta(
                    seconds=self.window_setting(room_id, ControlSetting.WINDOW_RESUME_AFTER)[0]
                ),
                room_temperature_c=state.current_temperature_c,
                frost_guard_was_active=guard_before,
                holiday=holiday,
                correction_k=self.correction_k,
            )
            plan = room_plan(inputs, self._clock.now())
            state.target_plan = plan
            self._check_override(state, plan)
            state.decision = decide_room(replace(inputs, override=state.override), self._clock)
            if state.decision.code != previous:
                state.reason_since = state.decision.timestamp
            if "frost_guard" in state.decision.params and not guard_before:
                self._hass.async_create_task(
                    self.control.async_logbook(
                        state.room.name,
                        "logbook_frost_guard",
                        setpoint=FROST_PROTECTION_SETPOINT_C,
                    )
                )
            state.demand_w = current_demand_w(
                state.heat_loss_w_per_k, state.decision.target_setpoint_c, outdoor
            )
            if state.has_actuators:
                self._plan(state, flow, spread, settings)
                self._save_later()
            self._update_sensor_issue(room_id, state)
        self._notify()
        if not self.startup_hold():
            self.control.schedule_apply()

    def _reported_valve_pct(self, state: RoomState) -> float | None:
        """Mean reported valve position of the room's thermostats (CTL-044)."""
        values = []
        for tid in state.thermostat_ids:
            # Only a reported position counts: a write-only setting (Sonoff valve_opening_degree,
            # 100 % from the factory) says nothing about where the valve is.
            entity = self.thermostats[tid].roles.get(Role.VALVE_READ)
            if entity and (value := numeric_state(self._hass, entity)) is not None:
                values.append(value)
        return sum(values) / len(values) if values else None

    def window_may_move_device(self, room_id: str) -> bool:
        """OVR-005: setpoint changes on the device now are likely its own window function."""
        state = self.rooms[room_id]
        return window_may_move_device(
            self._window_open_since(state), self._window_closed_since(state), self.now()
        )

    def _window_closed_since(self, state: RoomState) -> datetime | None:
        """Since when all contacts are closed; None while one is open or without contacts."""
        states = [self._hass.states.get(entity) for entity in state.room.window_entities]
        known = [s for s in states if s is not None]
        if not known or any(s.state == "on" for s in known):
            return None
        return max(s.last_changed for s in known)

    def _window_open_since(self, state: RoomState) -> datetime | None:
        opened = [
            s.last_changed
            for entity in state.room.window_entities
            if (s := self._hass.states.get(entity)) is not None and s.state == "on"
        ]
        return min(opened) if opened else None

    def _update_sensor_issue(self, room_id: str, state: RoomState) -> None:
        """RSN-004: a silent room sensor shows up under Settings > Repairs."""
        issue_id = f"sensor_stale_{room_id}"
        if state.decision is not None and state.decision.code is ReasonCode.SAFETY_SENSOR_STALE:
            ir.async_create_issue(
                self._hass,
                DOMAIN,
                issue_id,
                is_fixable=False,
                severity=ir.IssueSeverity.WARNING,
                translation_key="sensor_stale",
                translation_placeholders={
                    "room": state.room.name,
                    "sensor": state.room.temperature_entity,
                },
                learn_more_url=f"{DOCS_URL}/en/faq/safety_sensor_stale.md",
            )
        else:
            ir.async_delete_issue(self._hass, DOMAIN, issue_id)

    def _plan(
        self,
        state: RoomState,
        flow: float | None,
        spread: float | None,
        settings: ControllerSettings,
    ) -> None:
        """Compute what the valves should do (CTL-042: at most once per minute)."""
        assert state.decision is not None
        now = self._clock.now()
        if (
            state.plan is not None
            and state.plan_at is not None
            and state.plan_code is state.decision.code
            and now - state.plan_at < PLAN_EVERY
        ):
            # Sensor noise (e.g. a flow sensor toggling every few seconds) must not recompute
            # and rewrite the plan; a changed reason (window, stop, safety) is applied at once.
            return
        state.plan_at = now
        state.plan_code = state.decision.code
        if state.controller.state.last_output_pct is None:
            actual = self._reported_valve_pct(state)
            if actual is not None:
                state.controller.seed(actual)
        heaters = [self.heaters[h] for h in state.heater_ids]
        needs_flow = not heaters or any(
            h.energy_source is EnergySource.HEATING_CIRCUIT for h in heaters
        )
        state.feed_forward_missing = [
            name
            for name, value in (
                ("heat_load", state.heat_loss_w_per_k),
                ("radiator_output", state.rated_output_w if not heaters else 1.0),
                ("flow_temperature", flow if needs_flow else 0.0),
                ("room_temperature", state.current_temperature_c),
            )
            if value is None
        ]
        net = net_demand_w(
            state.demand_w * self._learned_factor(state) if state.demand_w is not None else None,
            state.heat_from_sources_w or 0.0,
        )
        # CTL-030: the position that holds the room at its target, so the output is computed
        # at the target, not at a room warmed by sun or devices.
        at_c = state.decision.target_setpoint_c or state.current_temperature_c
        if heaters:
            feed_forward = heater_feed_forward_pct(net, heaters, flow, at_c, spread)
            # ACT-063: the minimum opening protects the flow through valves; heaters have none.
            settings = replace(settings, min_opening_pct=0.0, opening_point_pct=0.0)
        else:
            # CTL-026, CTL-025: the room's own opening point and minimum.
            opening = self._room_opening_point_pct(state)
            settings = replace(
                settings,
                min_opening_pct=minimum_opening_pct(opening, self.min_opening_above_pct()),
                opening_point_pct=opening,
            )
            feed_forward = feed_forward_pct(
                net,
                state.rated_output_w,
                flow,
                at_c,
                spread,
                self.valve_flow_at_20_pct(),
                self._room_opening_point_pct(state),
            )
        state.plan = state.controller.step(
            ControllerInputs(
                target_c=state.decision.target_setpoint_c,
                room_c=state.current_temperature_c,
                feed_forward_pct=feed_forward,
                time_constant_h=time_constant_h(state.room.floor_area_m2, state.heat_loss_w_per_k),
                safety=state.decision.code is ReasonCode.SAFETY_SENSOR_STALE,
                settings=settings,
                window_open=is_closed_for_window(state.decision),
            ),
            self._clock.now(),
        )
        if heaters:
            self._plan_heaters(state, state.plan, now)

    def _plan_heaters(self, state: RoomState, plan: ControllerResult, now: datetime) -> None:
        """ACT-063: the room's share becomes time on two neighbouring stages per heater."""
        interrupt = bool({Limit.WINDOW, Limit.STOPPED} & set(plan.limits))
        for hid in state.heater_ids:
            heater, live = self.heaters[hid], self.heater_live[hid]
            running = None if heater.stage_setter else (live.last_running_stage or heater.stages)
            live.plan = stage_plan(plan.output_pct, heater, running_stage=running)
            if interrupt:
                live.cycler.interrupt()
                live.desired_stage = 0
            else:
                live.desired_stage = live.cycler.step(live.plan, now)

    # ----- heaters with stages (ACT-064 to ACT-066) --------------------------------------------

    def _sample_heaters(self) -> None:
        now = self._clock.now()
        for hid, heater in self.heaters.items():
            live = self.heater_live[hid]
            switch = self._hass.states.get(heater.switch_entity)
            known = switch is not None and switch.state not in (STATE_UNAVAILABLE, STATE_UNKNOWN)
            live.switch_on = (switch.state == "on") if known and switch is not None else None
            live.on_since = switch.last_changed if switch and live.switch_on else None
            live.off_since = switch.last_changed if switch and live.switch_on is False else None
            sensor_stage = (
                parse_stage(self._state_value(heater.stage_sensor), heater.stages)
                if heater.stage_sensor
                else None
            )
            setter_stage = (
                parse_stage(self._state_value(heater.stage_setter), heater.stages)
                if heater.stage_setter
                else None
            )
            live.stage, live.stage_source = current_stage(
                heater,
                switch_on=live.switch_on,
                sensor_stage=sensor_stage,
                setter_stage=setter_stage,
            )
            if live.stage:
                live.last_running_stage = live.stage
            if heater.stage_sensor:
                sensor = self._hass.states.get(heater.stage_sensor)
                zero_since = sensor.last_changed if sensor and sensor_stage == 0 else None
                self._update_heater_fault(hid, heater, live, sensor_stage, zero_since, now)

    def _state_value(self, entity_id: str | None) -> str | None:
        state = self._hass.states.get(entity_id) if entity_id else None
        return state.state if state is not None else None

    def _update_heater_fault(
        self,
        hid: str,
        heater: Heater,
        live: HeaterLive,
        sensor_stage: int | None,
        zero_since: datetime | None,
        now: datetime,
    ) -> None:
        """ACT-064: switched on, but nothing runs → problem, repair issue and logbook."""
        fault = heater_fault(
            on_since=live.on_since,
            zero_since=zero_since,
            stage=sensor_stage,
            now=now,
            was_fault=live.fault,
        )
        if fault == live.fault:
            return
        live.fault = fault
        room_name = self.rooms[heater.room_id].room.name if heater.room_id in self.rooms else ""
        issue_id = f"heater_not_running_{hid}"
        if not fault:
            ir.async_delete_issue(self._hass, DOMAIN, issue_id)
            return
        ir.async_create_issue(
            self._hass,
            DOMAIN,
            issue_id,
            is_fixable=False,
            severity=ir.IssueSeverity.WARNING,
            translation_key="heater_not_running",
            translation_placeholders={"heater": heater.name, "room": room_name},
            learn_more_url=f"{DOCS_URL}/en/faq/heater_not_running.md",
        )
        self._hass.async_create_task(
            self.control.async_logbook(room_name, "logbook_heater_not_running", heater=heater.name)
        )

    @callback
    def _notify(self) -> None:
        async_dispatcher_send(self._hass, update_signal(self._entry_id))

    async def _save(self) -> None:
        await self._store.async_save(self._data())

    def _hardware_key(self, room_id: str) -> str:
        state = self.rooms[room_id]
        key = hardware_key(self.thermostats[t] for t in state.thermostat_ids)
        if state.heater_ids:
            # CTL-045: other heaters make the learned correction meaningless, too.
            key += ";" + ";".join(sorted(heater_key(self.heaters[h]) for h in state.heater_ids))
        return key

    @callback
    def _save_later(self) -> None:
        """CTL-040: the controller state changes every minute; write it at most that often."""
        self._store.async_delay_save(self._data, CONTROLLER_SAVE_DELAY_S)

    def _data(self) -> dict[str, Any]:
        return (
            {
                "controller": {
                    rid: s.controller.snapshot() for rid, s in self.rooms.items() if s.plan
                },
                "controller_hardware": {
                    rid: self._hardware_key(rid) for rid, s in self.rooms.items() if s.plan
                },
                "saved_at": self._clock.now().isoformat(),
                "overrides": {key.value: value for key, value in self.overrides.items()},
                MIN_OPENING_RELATIVE_KEY: True,
                "room_overrides": {
                    rid: {key.value: value for key, value in values.items()}
                    for rid, values in self.room_overrides.items()
                },
                "setpoints": {rid: s.user_setpoint_c for rid, s in self.rooms.items()},
                "holiday": {
                    "until": self.holiday_until.isoformat() if self.holiday_until else None,
                    "kind": self.holiday_kind.value,
                },
                "central_mode": self.central_mode.value,
                "correction_k": self.correction_k,
                "manual_overrides": {
                    rid: {
                        "value": s.override.value_c,
                        "source": s.override.source.value,
                        "signature": s.override_signature,
                    }
                    for rid, s in self.rooms.items()
                    if s.override is not None
                },
                "sizing": {
                    "curve": [
                        [h.hour.isoformat(), round(h.outdoor_c, 2), round(h.flow_c, 2)]
                        for h in self.curve_hours
                    ],
                    "full_open": {
                        rid: [h.isoformat() for h in s.full_open_hours]
                        for rid, s in self.rooms.items()
                        if s.full_open_hours
                    },
                },
                "learning": {
                    rid: {
                        "key": self.learning_key(rid),
                        "observations": [
                            [o.hour.isoformat(), round(o.ratio, 4), o.night]
                            for o in s.learn_observations
                        ],
                        "logged_pct": s.learned_logged_pct,
                    }
                    for rid, s in self.rooms.items()
                    if s.learn_observations
                },
            }
            | self.control.dump()
            | self.child_lock.dump()
        )


def local_time(moment: datetime) -> str:
    """Logbook format for a moment: local date and time, without seconds."""
    return dt_util.as_local(moment).strftime("%Y-%m-%d %H:%M")


def numeric_state(hass: HomeAssistant, entity_id: str) -> float | None:
    state = hass.states.get(entity_id)
    if state is None or state.state in (STATE_UNAVAILABLE, STATE_UNKNOWN):
        return None
    try:
        return float(state.state)
    except ValueError:
        return None
