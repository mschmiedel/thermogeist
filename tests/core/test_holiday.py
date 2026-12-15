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
HEAT_UP = timedelta(hours=24)
HOLIDAY_LENGTH = timedelta(days=3)


def holiday(until: datetime | None) -> Holiday:
    return Holiday(until=until, setback_k=4.0, floor_c=15.0, preheat=HEAT_UP)


def inputs(
    clock: FakeTimeProvider,
    setpoint: float = 21.0,
    until: datetime | None = None,
    manual: float | None = None,
    **extra: object,
) -> RoomInputs:
    return RoomInputs(
        user_setpoint_c=setpoint,
        central_mode=CentralMode.HOLIDAY,
        temperature_valid_since=clock.now(),
        holiday=holiday(until),
        override=None if manual is None else Override(manual, OverrideSource.DEVICE),
        **extra,  # type: ignore[arg-type]
    )


def test_holiday_target_per_room() -> None:
    """Scenario: SCN-HOL-001"""
    clock = FakeTimeProvider(START)

    targets = {}
    for setpoint in (22.0, 21.0, 17.0, 12.0):
        decision = decide_room(inputs(clock, setpoint), clock)
        assert decision.code is ReasonCode.HOLIDAY
        assert decision.params == {"kind": "shift", "setback_k": 4.0, "floor_c": 15.0}
        assert decision.chain is not None
        assert decision.chain.target_c == decision.target_setpoint_c
        targets[setpoint] = decision.target_setpoint_c

    assert targets == {22.0: 18.0, 21.0: 17.0, 17.0: 15.0, 12.0: 12.0}


def test_heating_up_before_the_end() -> None:
    """Scenario: SCN-HOL-002"""
    clock = FakeTimeProvider(START)
    until = START + HOLIDAY_LENGTH

    clock.advance(HOLIDAY_LENGTH - HEAT_UP - timedelta(seconds=1))
    before = decide_room(inputs(clock, until=until), clock)
    assert before.code is ReasonCode.HOLIDAY
    assert before.target_setpoint_c == 17.0
    assert before.params["until"] == until.isoformat()

    clock.advance(timedelta(seconds=1))
    heating_up = decide_room(inputs(clock, until=until), clock)
    assert heating_up.code is ReasonCode.HOLIDAY_PREHEAT
    assert heating_up.target_setpoint_c == 21.0
    assert heating_up.params == {"until": until.isoformat(), "setpoint": 21.0}

    clock.advance(HEAT_UP)
    over = decide_room(inputs(clock, until=until), clock)
    assert over.code is ReasonCode.SETPOINT
    assert over.target_setpoint_c == 21.0


def test_precedence_over_holiday() -> None:
    """Scenario: SCN-HOL-003"""
    clock = FakeTimeProvider(START)
    window = inputs(clock, window_open_since=START - timedelta(minutes=1))
    assert decide_room(window, clock).code is ReasonCode.WINDOW_OPEN

    silent = inputs(clock)
    clock.advance(timedelta(hours=7))
    assert decide_room(silent, clock).code is ReasonCode.SAFETY_SENSOR_STALE


def test_manual_target_during_holiday() -> None:
    """Scenario: SCN-HOL-004"""
    clock = FakeTimeProvider(START)
    until = START + HOLIDAY_LENGTH

    warmer = decide_room(inputs(clock, until=until, manual=19.0), clock)
    assert warmer.code is ReasonCode.MANUAL_OVERRIDE
    assert warmer.target_setpoint_c == 19.0
    assert warmer.params == {
        "value": 19.0,
        "source": "device",
        "until": (until - HEAT_UP).isoformat(),
    }
    assert warmer.chain is not None
    assert warmer.chain.explained().endswith("→ manual 19 = 19")

    colder = decide_room(inputs(clock, until=until, manual=10.0), clock)
    assert colder.target_setpoint_c == 10.0

    away = room_plan(inputs(clock, until=until), clock.now())
    clock.advance(HOLIDAY_LENGTH - HEAT_UP)
    heating_up = room_plan(inputs(clock, until=until), clock.now())
    assert heating_up.code is ReasonCode.HOLIDAY_PREHEAT
    assert heating_up.signature != away.signature
