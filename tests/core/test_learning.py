# SPDX-License-Identifier: MIT
"""Learning stage 1 (spec LRN-030 to LRN-033)."""

from datetime import UTC, datetime, timedelta

import pytest

from custom_components.thermogeist.core.learning import (
    LearningState,
    Observation,
    QuietHourCollector,
    Sample,
    learned_demand,
)

START = datetime(2026, 11, 22, 0, 0, tzinfo=UTC)


def quiet(**overrides: object) -> Sample:
    values: dict[str, object] = {
        "quiet": True,
        "room_c": 21.0,
        "target_c": 21.0,
        "received_w": 150.0,
        "demand_w": 300.0,
        "night": True,
    }
    values.update(overrides)
    return Sample(**values)  # type: ignore[arg-type]


def close(collector: QuietHourCollector, at: datetime) -> Observation | None:
    return collector.add(at, quiet())


def test_only_quiet_hours_are_observed() -> None:
    """Scenario: SCN-LRN-001"""
    collector = QuietHourCollector()
    t = START
    for _ in range(2):
        for minute in range(60):
            observation = collector.add(t + timedelta(minutes=minute), quiet())
        t += timedelta(hours=1)
    observation = close(collector, t)
    assert observation is not None
    assert observation.ratio == pytest.approx(0.5)
    assert observation.night

    window = [quiet()] * 59 + [quiet(quiet=False)]
    for minute, sample in enumerate(window):
        collector.add(t + timedelta(minutes=minute), sample)
    t += timedelta(hours=1)
    assert close(collector, t) is None

    for minute in range(1, 60):
        collector.add(t + timedelta(minutes=minute), quiet())
    t += timedelta(hours=1)
    assert close(collector, t) is None  # the hour before had a window

    for minute in range(1, 60):
        collector.add(t + timedelta(minutes=minute), quiet(room_c=22.2))
    t += timedelta(hours=1)
    assert close(collector, t) is None  # too far from its target

    for minute in range(1, 60):
        collector.add(t + timedelta(minutes=minute), quiet(demand_w=40.0))
    t += timedelta(hours=1)
    assert close(collector, t) is None  # demand too small to compare


def run_hour(
    collector: QuietHourCollector, t: datetime, samples: list[Sample]
) -> Observation | None:
    """Feed one hour of 60 minute samples; returns what closing the hour before gave."""
    observation = collector.add(t, samples[0])
    for minute, sample in enumerate(samples[1:], start=1):
        collector.add(t + timedelta(minutes=minute), sample)
    return observation


def test_wider_band_and_open_valves_only() -> None:
    """Scenario: SCN-LRN-005"""
    collector = QuietHourCollector()
    t = START
    below = [quiet(target_c=21.5, room_c=20.7)] * 60
    closed = [quiet(target_c=21.5, room_c=22.0, heating=False)] * 60
    five_open = [quiet(target_c=21.5, room_c=22.0)] * 5 + closed[5:]
    six_open = [quiet(target_c=21.5, room_c=22.0)] * 6 + closed[6:]

    run_hour(collector, t, below)  # the quiet hour before
    run_hour(collector, t + timedelta(hours=1), below)
    observation = run_hour(collector, t + timedelta(hours=2), five_open)
    assert observation is not None  # 0.8 K below its target, steady, valve open
    assert observation.ratio == pytest.approx(0.5)

    observation = run_hour(collector, t + timedelta(hours=3), six_open)
    assert observation is None  # radiators gave heat in only 5 of 60 minutes

    observation = run_hour(collector, t + timedelta(hours=4), closed)
    assert observation is not None  # 6 of 60 minutes: 10 % is enough


def observations(
    count: int, ratio: float, *, night: bool = True, days: int = 4
) -> list[Observation]:
    return [
        Observation(START + timedelta(days=i % days, hours=i // days), ratio, night)
        for i in range(count)
    ]


def test_learned_demand_from_observations() -> None:
    """Scenario: SCN-LRN-002"""
    now = START + timedelta(days=5)

    early = learned_demand(observations(20, 0.5), now)
    assert early.state is LearningState.LEARNING
    assert early.factor is None
    assert early.factor_at(night=True) is None

    settled = learned_demand([*observations(30, 0.5), *observations(2, 3.0)], now)
    assert settled.state is LearningState.SETTLED
    assert settled.factor == pytest.approx(0.5)

    assert learned_demand(observations(30, 0.1), now).factor == pytest.approx(0.25)

    split = learned_demand(
        [*observations(15, 0.4, night=True), *observations(15, 0.8, night=False)], now
    )
    assert split.factor_at(night=True) == pytest.approx(0.4)
    assert split.factor_at(night=False) == pytest.approx(0.8)
    similar = learned_demand(
        [*observations(15, 0.5, night=True), *observations(15, 0.55, night=False)], now
    )
    assert similar.night is None
    assert similar.factor_at(night=True) == similar.factor_at(night=False)

    old = learned_demand(observations(30, 0.5), START + timedelta(days=30))
    assert old.hours == 0
