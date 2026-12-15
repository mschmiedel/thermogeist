# SPDX-License-Identifier: MIT
from datetime import UTC, datetime, timedelta

from custom_components.thermogeist.core.decisions import (
    Override,
    OverrideSource,
    ReasonCode,
    RoomInputs,
    decide_room,
    room_plan,
)
from custom_components.thermogeist.core.holiday import Holiday
from custom_components.thermogeist.core.house import CentralMode
from custom_components.thermogeist.core.time_provider import FakeTimeProvider

START = datetime(2026, 12, 20, 10, 0, tzinfo=UTC)
OVERRIDE = Override(23.0, OverrideSource.HA)


def inputs(clock: FakeTimeProvider, **extra: object) -> RoomInputs:
    values: dict[str, object] = {
        "user_setpoint_c": 21.0,
        "central_mode": CentralMode.AUTO,
        "temperature_valid_since": clock.now(),
    }
    values.update(extra)
    return RoomInputs(**values)  # type: ignore[arg-type]


def test_override_sets_target_rules_win() -> None:
    """Scenario: SCN-OVR-001"""
    clock = FakeTimeProvider(START)

    decision = decide_room(inputs(clock, override=OVERRIDE), clock)
    assert decision.code is ReasonCode.MANUAL_OVERRIDE
    assert decision.target_setpoint_c == 23.0
    assert decision.params == {"value": 23.0, "source": "ha"}
    assert decision.chain is not None
    assert decision.chain.explained() == "21 → manual 23 = 23"

    window = inputs(clock, override=OVERRIDE, window_open_since=START - timedelta(minutes=1))
    windowed = decide_room(window, clock)
    assert windowed.code is ReasonCode.WINDOW_OPEN
    assert windowed.chain is not None
    assert windowed.chain.target_c == 23.0

    stopped = decide_room(inputs(clock, override=OVERRIDE, central_mode=CentralMode.STOP), clock)
    assert stopped.code is ReasonCode.CENTRAL_STOP
    assert stopped.target_setpoint_c is None


def test_plan_signature() -> None:
    """Scenario: SCN-OVR-002"""
    clock = FakeTimeProvider(START)
    first = room_plan(inputs(clock), clock.now()).signature

    clock.advance(timedelta(days=1))
    assert room_plan(inputs(clock), clock.now()).signature == first
    assert room_plan(inputs(clock, user_setpoint_c=21.5), clock.now()).signature != first

    holiday = Holiday(until=None, setback_k=4.0, floor_c=15.0, preheat=timedelta(hours=24))
    away = inputs(clock, central_mode=CentralMode.HOLIDAY, holiday=holiday)
    assert room_plan(away, clock.now()).signature != first
