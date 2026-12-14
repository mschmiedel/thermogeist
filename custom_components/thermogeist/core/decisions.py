# SPDX-License-Identifier: MIT
"""The central decision point and reason catalogue (ARC-003, RSN-001, RSN-002, RUL-013 to RUL-015).

Every decision about what a room aims for is made here and carries a reason code. Nothing
changes silently.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import StrEnum
from typing import Any

from .holiday import Holiday, HolidayKind, HolidayPhase, holiday_layers
from .house import FROST_PROTECTION_SETPOINT_C, CentralMode
from .target import (
    Layer,
    LayerKind,
    LayerSource,
    TargetChain,
    apply_layers,
    correction_layers,
)
from .time_provider import TimeProvider


class Severity(StrEnum):
    INFO = "info"
    NOTICE = "notice"
    SAFETY = "safety"


class ReasonCode(StrEnum):
    """Stable reason codes. Each one has en/de texts and an FAQ entry (RSN-005)."""

    SETPOINT = "setpoint"
    CENTRAL_STOP = "central_stop"
    FROST_PROTECTION = "frost_protection"
    SAFETY_SENSOR_STALE = "safety_sensor_stale"
    WINDOW_OPEN = "window_open"
    HOLIDAY = "holiday"
    HOLIDAY_PREHEAT = "holiday_preheat"
    MANUAL_OVERRIDE = "manual_override"
    STARTUP_HOLD = "startup_hold"
    DEVICE_OVERRIDES_VALVE = "device_overrides_valve"


CATALOGUE: dict[ReasonCode, Severity] = {
    ReasonCode.SETPOINT: Severity.INFO,
    ReasonCode.CENTRAL_STOP: Severity.NOTICE,
    ReasonCode.FROST_PROTECTION: Severity.NOTICE,
    ReasonCode.SAFETY_SENSOR_STALE: Severity.SAFETY,
    ReasonCode.WINDOW_OPEN: Severity.NOTICE,
    ReasonCode.HOLIDAY: Severity.NOTICE,
    ReasonCode.HOLIDAY_PREHEAT: Severity.INFO,
    ReasonCode.MANUAL_OVERRIDE: Severity.INFO,
    ReasonCode.STARTUP_HOLD: Severity.INFO,
    # Thermostat-level: reported in the logbook and as a repair issue, not as a room reason.
    ReasonCode.DEVICE_OVERRIDES_VALVE: Severity.SAFETY,
}

# LRN-030, DIA-015: the room holds a target someone chose; good hours for learning and checks.
HOLDING_A_TARGET = frozenset({ReasonCode.SETPOINT, ReasonCode.MANUAL_OVERRIDE})

# RUL-013: an unavailable room sensor is not trusted after this long; a short gap (radio or
# Zigbee2MQTT restart) does not count. A dead battery or lost radio shows up as unavailable.
SENSOR_UNAVAILABLE_AFTER = timedelta(minutes=15)
# RUL-013: many sensors report only on change (SwitchBot Meter Plus: up to 4.4 h silent in a
# calm night); only this much silence of an otherwise available sensor counts as frozen.
SENSOR_SILENT_AFTER = timedelta(hours=6)
# RUL-014: a window counts as open after 30 s, so a quick airing of a few seconds is ignored.
WINDOW_OPEN_AFTER = timedelta(seconds=30)
# RUL-014: heating resumes only after all contacts were closed for 10 s; switching from fully
# open to tilted passes through "closed" for a moment.
WINDOW_RESUME_AFTER = timedelta(seconds=10)
WINDOW_DELAY_MAX = timedelta(seconds=600)
# OVR-005: a device that has its own window function changes its setpoint when the window opens
# and puts it back right after closing (Bosch: within a second). Two minutes cover that and the
# 20 s debounce (OVR-002) with room to spare; a knob turned later counts again.
WINDOW_DEVICE_GRACE = timedelta(minutes=2)
# RUL-015: the frost guard ends 1 K above the frost setpoint, so it does not toggle every minute.
FROST_GUARD_HYSTERESIS_K = 1.0


@dataclass(frozen=True, slots=True)
class RoomInputs:
    """What the decision for one room depends on."""

    user_setpoint_c: float
    central_mode: CentralMode
    temperature_valid_since: datetime | None
    """Last time the room temperature sensor reported a valid value."""
    temperature_unavailable_since: datetime | None = None
    """Since when the sensor has been unavailable or not a number; None while it has a value."""
    window_open_since: datetime | None = None
    """Since when a window contact of the room is open, None if all are closed."""
    startup_hold: bool = False
    """ACT-045: Home Assistant started less than 90 s ago; nothing is written yet."""
    window_closed_since: datetime | None = None
    """Since when all window contacts of the room are closed, None while one is open."""
    window_was_active: bool = False
    """The previous decision was ``window_open`` (RUL-014: resume only after the delay)."""
    window_open_after: timedelta = WINDOW_OPEN_AFTER
    window_resume_after: timedelta = WINDOW_RESUME_AFTER
    room_temperature_c: float | None = None
    frost_guard_was_active: bool = False
    """RUL-015: hysteresis state of the frost guard from the previous decision."""
    holiday: Holiday | None = None
    """RUL-050: the holiday settings; only used while the central mode is ``holiday``."""
    override: Override | None = None
    """OVR-003: a value set by hand, until the next change."""
    correction_k: float = 0.0
    """RUL-062: the house correction."""


@dataclass(frozen=True, slots=True)
class Decision:
    """What the room aims for, and why."""

    code: ReasonCode
    target_setpoint_c: float | None
    """None means: do not heat."""
    timestamp: datetime
    params: dict[str, float | str] = field(default_factory=dict)
    chain: TargetChain | None = None
    """RUL-061: how the planned target came about (also while a rule replaces it)."""

    @property
    def severity(self) -> Severity:
        return CATALOGUE[self.code]


class OverrideSource(StrEnum):
    """Where an override came from (OVR-011)."""

    DEVICE = "device"
    HA = "ha"


@dataclass(frozen=True, slots=True)
class Override:
    """OVR-003: a value set by hand, until the next change."""

    value_c: float
    source: OverrideSource


@dataclass(frozen=True, slots=True)
class Plan:
    """What the room aims for from its base and layers, before overrides and rules."""

    code: ReasonCode
    base_c: float
    layers: tuple[Layer, ...]
    params: dict[str, float | str]
    next_change: datetime | None
    """The next change known in advance (start of heating up, end of holiday)."""

    @property
    def chain(self) -> TargetChain:
        return apply_layers(self.base_c, self.layers)

    @property
    def signature(self) -> str:
        """OVR-003: an override ends as soon as this differs from when it was set."""
        layers = ";".join(f"{x.source.value}:{x.kind.value}:{x.value:g}" for x in self.layers)
        return f"{self.code.value}|{self.base_c:g}|{layers}"


def room_plan(inputs: RoomInputs, now: datetime) -> Plan:
    """RUL-060, RUL-062: base plus the house correction, or the holiday layers instead."""
    base = inputs.user_setpoint_c
    correction = inputs.correction_k
    holiday = inputs.holiday
    if inputs.central_mode is CentralMode.HOLIDAY and holiday is not None:
        phase = holiday.phase(now)
        params: dict[str, float | str] = {}
        if holiday.until is not None:
            params["until"] = holiday.until.isoformat()
        if phase is HolidayPhase.PREHEAT:
            params["setpoint"] = base
            layers = correction_layers(base, correction)
            return Plan(ReasonCode.HOLIDAY_PREHEAT, base, layers, params, holiday.until)
        if phase is HolidayPhase.AWAY:
            params["kind"] = holiday.kind.value
            if holiday.kind is HolidayKind.SET:
                params["target_c"] = holiday.target_c
            else:
                params["setback_k"] = holiday.setback_k
            params["floor_c"] = holiday.floor_c
            if correction != 0:
                params["correction_ignored_k"] = correction  # RUL-062
            layers = holiday_layers(base, holiday)
            return Plan(ReasonCode.HOLIDAY, base, layers, params, holiday.preheat_from())
        # RUL-054: over; the house goes back to auto, until then the setpoint applies.
    params = {"setpoint": base}
    if correction != 0:
        params["correction_k"] = correction
    return Plan(ReasonCode.SETPOINT, base, correction_layers(base, correction), params, None)


def decide_room(inputs: RoomInputs, clock: TimeProvider) -> Decision:
    """Apply the fixed precedence (RUL-030): safety, central mode, window, override, plan."""
    now = clock.now()
    plan = room_plan(inputs, now)
    chain = plan.chain
    override = inputs.override
    if override is not None:
        chain = apply_layers(
            plan.base_c,
            (*plan.layers, Layer(LayerSource.MANUAL, LayerKind.SET, override.value_c)),
        )
    if (params := sensor_failure(inputs, now)) is not None:
        return Decision(ReasonCode.SAFETY_SENSOR_STALE, chain.target_c, now, params, chain)
    if inputs.central_mode is CentralMode.STOP:
        return Decision(ReasonCode.CENTRAL_STOP, None, now, chain=chain)
    if inputs.central_mode is CentralMode.FROST_PROTECTION:
        return Decision(
            ReasonCode.FROST_PROTECTION,
            FROST_PROTECTION_SETPOINT_C,
            now,
            {"setpoint": FROST_PROTECTION_SETPOINT_C},
            chain,
        )
    if window_active(inputs, now):
        params = {}
        if inputs.window_open_since is not None:
            params["open_minutes"] = round((now - inputs.window_open_since).total_seconds() / 60)
        if frost_guard_active(inputs):
            params["frost_guard"] = "on"
        return Decision(ReasonCode.WINDOW_OPEN, FROST_PROTECTION_SETPOINT_C, now, params, chain)
    if override is not None:
        params = {"value": override.value_c, "source": override.source.value}
        if plan.next_change is not None:
            params["until"] = plan.next_change.isoformat()
        return Decision(ReasonCode.MANUAL_OVERRIDE, chain.target_c, now, params, chain)
    if inputs.startup_hold and plan.code is ReasonCode.SETPOINT:
        return Decision(ReasonCode.STARTUP_HOLD, chain.target_c, now, chain=chain)
    return Decision(plan.code, chain.target_c, now, dict(plan.params), chain)


def chain_attributes(decision: Decision | None) -> dict[str, Any]:
    """RUL-061: the target chain for entity attributes."""
    if decision is None or decision.chain is None:
        return {"target_explained": None, "target_chain": None}
    return {
        "target_explained": decision.chain.explained(),
        "target_chain": decision.chain.as_data(),
    }


def sensor_failure(inputs: RoomInputs, now: datetime) -> dict[str, float | str] | None:
    """RUL-013: parameters of a sensor failure, None while the room temperature is trusted."""
    age = now - inputs.temperature_valid_since if inputs.temperature_valid_since else None
    gone = inputs.temperature_unavailable_since
    if gone is not None and now - gone >= SENSOR_UNAVAILABLE_AFTER:
        return {
            "cause": "unavailable",
            "unavailable_minutes": round((now - gone).total_seconds() / 60),
            "limit_minutes": SENSOR_UNAVAILABLE_AFTER.total_seconds() / 60,
        }
    if age is not None and age < SENSOR_SILENT_AFTER:
        return None
    if age is None and gone is not None:
        return None  # unavailable since start-up: within its grace period
    params: dict[str, float | str] = {
        "cause": "silent",
        "limit_minutes": SENSOR_SILENT_AFTER.total_seconds() / 60,
    }
    if age is not None:
        params["silent_minutes"] = round(age.total_seconds() / 60)
    return params


def window_active(inputs: RoomInputs, now: datetime) -> bool:
    """RUL-014: close after the open delay; resume only after the closed delay."""
    opened = inputs.window_open_since
    if opened is not None and now - opened >= inputs.window_open_after:
        return True
    if not inputs.window_was_active:
        return False
    if opened is not None:
        # Re-opened during the resume delay (e.g. switching to tilted): stay closed.
        return True
    closed = inputs.window_closed_since
    return closed is not None and now - closed < inputs.window_resume_after


def frost_guard_active(inputs: RoomInputs) -> bool:
    """RUL-015: heat to the frost setpoint although the window is open."""
    room = inputs.room_temperature_c
    if room is None:
        return inputs.frost_guard_was_active
    if room < FROST_PROTECTION_SETPOINT_C:
        return True
    if room > FROST_PROTECTION_SETPOINT_C + FROST_GUARD_HYSTERESIS_K:
        return False
    return inputs.frost_guard_was_active


def is_closed_for_window(decision: Decision) -> bool:
    """The valve stays closed: window open and no frost guard."""
    return decision.code is ReasonCode.WINDOW_OPEN and "frost_guard" not in decision.params


def window_may_move_device(
    window_open_since: datetime | None, window_closed_since: datetime | None, now: datetime
) -> bool:
    """OVR-005: a window is open, or was closed only moments ago.

    In this time a changed device setpoint is likely the device's own window function, not a
    person at the knob.
    """
    if window_open_since is not None:
        return True
    return window_closed_since is not None and now - window_closed_since < WINDOW_DEVICE_GRACE
