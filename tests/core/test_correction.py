# SPDX-License-Identifier: MIT
from datetime import UTC, datetime, timedelta

from custom_components.thermogeist.core.decisions import (
    ReasonCode,
    RoomInputs,
    decide_room,
)
from custom_components.thermogeist.core.holiday import Holiday, HolidayKind
from custom_components.thermogeist.core.house import CentralMode
from custom_components.thermogeist.core.time_provider import FakeTimeProvider

START = datetime(2026, 12, 20, 10, 0, tzinfo=UTC)


def inputs(clock: FakeTimeProvider, base: float, **extra: object) -> RoomInputs:
    values: dict[str, object] = {
        "user_setpoint_c": base,
        "central_mode": CentralMode.AUTO,
        "temperature_valid_since": clock.now(),
    }
    values.update(extra)
    return RoomInputs(**values)  # type: ignore[arg-type]


def test_correction_shifts_rooms() -> None:
    """Scenario: SCN-TGT-004"""
    clock = FakeTimeProvider(START)

    colder = decide_room(inputs(clock, 21.0, correction_k=-1.0), clock)
    assert colder.code is ReasonCode.SETPOINT
    assert colder.target_setpoint_c == 20.0
    assert colder.params["correction_k"] == -1.0
    assert colder.chain is not None
    assert colder.chain.explained() == "21 → correction -1 K = 20"

    plain = decide_room(inputs(clock, 21.0), clock)
    assert plain.target_setpoint_c == 21.0
    assert "correction_k" not in plain.params
    assert plain.chain is not None
    assert plain.chain.explained() == "21"

    high = decide_room(inputs(clock, 29.0, correction_k=2.0), clock)
    assert high.target_setpoint_c == 30.0
    assert high.chain is not None
    assert high.chain.explained().endswith("→ limits ≤ 30 = 30")
    low = decide_room(inputs(clock, 6.0, correction_k=-2.0), clock)
    assert low.target_setpoint_c == 5.0


def test_holiday_set_and_correction() -> None:
    """Scenario: SCN-HOL-013"""
    clock = FakeTimeProvider(START)
    until = START + timedelta(days=5)

    def holiday(kind: HolidayKind) -> Holiday:
        return Holiday(
            until=until,
            setback_k=4.0,
            floor_c=15.0,
            preheat=timedelta(hours=24),
            kind=kind,
            target_c=16.0,
        )

    def target(base: float, kind: HolidayKind) -> float | None:
        room = inputs(
            clock,
            base,
            central_mode=CentralMode.HOLIDAY,
            holiday=holiday(kind),
            correction_k=-1.0,
        )
        return decide_room(room, clock).target_setpoint_c

    assert [target(b, HolidayKind.SET) for b in (22.0, 21.0, 12.0)] == [16.0, 16.0, 12.0]
    room = inputs(
        clock,
        22.0,
        central_mode=CentralMode.HOLIDAY,
        holiday=holiday(HolidayKind.SET),
        correction_k=-1.0,
    )
    params = decide_room(room, clock).params
    assert params["kind"] == "set"
    assert params["target_c"] == 16.0
    assert params["correction_ignored_k"] == -1.0
    assert "setback_k" not in params

    assert target(21.0, HolidayKind.SHIFT) == 17.0

    clock.advance(timedelta(days=4))
    assert target(21.0, HolidayKind.SHIFT) == 20.0
