# SPDX-License-Identifier: MIT
from datetime import UTC, datetime, timedelta

import pytest

from custom_components.thermogeist.core.controller import (
    ControllerInputs,
    ControllerSettings,
    Limit,
    RoomController,
    feed_forward_pct,
)
from custom_components.thermogeist.core.radiator import available_output_w, time_constant_h
from custom_components.thermogeist.core.time_provider import FakeTimeProvider
from custom_components.thermogeist.core.valve import heat_share_at_valve

HEAT_PUMP = ControllerSettings(min_opening_pct=40.0, dead_band_k=0.5, max_change_pct_per_30min=10.0)
START = datetime(2026, 12, 1, tzinfo=UTC)


def inputs(**overrides: object) -> ControllerInputs:
    values: dict[str, object] = {
        "target_c": 20.0,
        "room_c": 20.0,
        "feed_forward_pct": 60.0,
        "time_constant_h": 10.0,
        "safety": False,
        "settings": HEAT_PUMP,
    }
    values.update(overrides)
    return ControllerInputs(**values)  # type: ignore[arg-type]


def test_feed_forward_inverts_typical_valve_characteristic() -> None:
    """Scenario: SCN-CTL-007"""
    available = available_output_w(2000.0, 40.0, 20.0)
    assert available == pytest.approx(2000.0 * (17.5 / 49.8) ** 1.3)
    valve = feed_forward_pct(400.0, 2000.0, 40.0, 20.0)
    assert valve is not None
    assert heat_share_at_valve(valve, 40.0, 20.0) == pytest.approx(400.0 / available, abs=1e-6)
    assert valve == pytest.approx(23.3, abs=0.1)
    assert feed_forward_pct(400.0, 2000.0, 40.0, 20.0, flow_at_20_pct=50.0) < valve
    assert feed_forward_pct(400.0, 2000.0, 22.0, 20.0) == 100.0
    assert feed_forward_pct(None, 2000.0, 40.0, 20.0) is None
    assert feed_forward_pct(400.0, None, 40.0, 20.0) is None
    assert time_constant_h(20.0, 20.0) == pytest.approx(46.0)


def test_stop_and_safety_override_regulation() -> None:
    """Scenario: SCN-CTL-006"""
    clock = FakeTimeProvider(START)
    controller = RoomController()

    stopped = controller.step(inputs(target_c=None), clock.now())
    assert stopped.output_pct == 0.0
    assert stopped.limits == (Limit.STOPPED,)

    clock.advance(timedelta(minutes=1))
    safe = controller.step(inputs(safety=True), clock.now())
    assert safe.output_pct == 40.0
    assert safe.limits == (Limit.SAFETY,)

    boiler = ControllerSettings(min_opening_pct=0.0, dead_band_k=0.2, max_change_pct_per_30min=30.0)
    safe_boiler = RoomController().step(inputs(safety=True, settings=boiler), clock.now())
    assert safe_boiler.output_pct == 20.0


def test_dead_band_calms_proportional_part_only() -> None:
    """Scenario: SCN-CTL-008"""
    clock = FakeTimeProvider(START)
    controller = RoomController()
    first = controller.step(inputs(room_c=20.4), clock.now())
    assert first.proportional_pct == 0.0
    assert first.output_pct == 60.0

    clock.advance(timedelta(hours=1))
    second = controller.step(inputs(room_c=20.4), clock.now())
    assert second.proportional_pct == 0.0
    # The result shows the integral used for this step; the updated value applies next step.
    assert controller.state.integral_pct == pytest.approx(-15.0 * 0.4 * 1 / 10.0)


def test_output_does_not_twitch_on_rounding() -> None:
    """Scenario: SCN-CTL-009"""
    clock = FakeTimeProvider(START)
    controller = RoomController()
    outputs = []
    for ff in (60.4, 60.6, 60.4, 60.6):
        outputs.append(controller.step(inputs(feed_forward_pct=ff), clock.now()).output_pct)
        clock.advance(timedelta(minutes=1))
    clock.advance(timedelta(minutes=10))  # long enough for the rate limit
    outputs.append(controller.step(inputs(feed_forward_pct=61.2), clock.now()).output_pct)
    assert outputs == [60.0, 60.0, 60.0, 60.0, 61.0]


def test_window_closes_at_once_and_resumes_where_it_was() -> None:
    """Scenario: SCN-CTL-010"""
    clock = FakeTimeProvider(START)
    controller = RoomController()
    before = controller.step(inputs(feed_forward_pct=60.0), clock.now())
    assert before.output_pct == 60.0

    clock.advance(timedelta(minutes=1))
    window = controller.step(inputs(window_open=True), clock.now())
    assert window.output_pct == 0.0
    assert window.limits == (Limit.WINDOW,)

    clock.advance(timedelta(minutes=20))
    after = controller.step(inputs(feed_forward_pct=60.0), clock.now())
    assert after.output_pct == 60.0


def test_start_value_is_removed_when_feed_forward_arrives() -> None:
    """Scenario: SCN-CTL-011"""
    clock = FakeTimeProvider(START)
    controller = RoomController()

    controller.step(inputs(feed_forward_pct=None), clock.now())
    assert controller.state.integral_pct == 20.0

    clock.advance(timedelta(minutes=1))
    controller.step(inputs(feed_forward_pct=36.9), clock.now())
    assert controller.state.integral_pct == pytest.approx(0.0)

    clock.advance(timedelta(minutes=1))
    controller.step(inputs(feed_forward_pct=None), clock.now())
    assert controller.state.integral_pct == pytest.approx(20.0)


def test_room_above_target_never_gets_more_heat() -> None:
    """Scenario: SCN-CTL-014"""
    clock = FakeTimeProvider(START)
    controller = RoomController()
    first = controller.step(inputs(room_c=20.3, feed_forward_pct=30.0), clock.now())

    clock.advance(timedelta(minutes=15))
    result = controller.step(inputs(room_c=20.3, feed_forward_pct=54.0), clock.now())

    assert result.output_pct == first.output_pct  # 40 % minimum opening, no increase
    assert Limit.HOLD_WHEN_WARM in result.limits


def test_seeded_controller_is_rate_limited_from_the_first_step() -> None:
    """Scenario: SCN-CTL-015"""
    clock = FakeTimeProvider(START)
    controller = RoomController()
    controller.seed(45.0)  # above the 40 % minimum opening, which is always reached at once

    result = controller.step(inputs(feed_forward_pct=64.0), clock.now())

    assert result.output_pct == pytest.approx(45.0, abs=0.5)
    assert Limit.RATE_LIMIT in result.limits


def test_state_survives_a_restart_but_not_a_long_outage() -> None:
    """Scenario: SCN-CTL-016"""
    before = RoomController()
    before.state.integral_pct = -7.5
    before.state.min_opening_relaxed = True
    snapshot = before.snapshot()
    saved = datetime(2026, 1, 15, 6, 0, tzinfo=UTC)

    after = RoomController()
    assert after.restore(snapshot, saved, saved + timedelta(minutes=5))
    assert after.state.integral_pct == -7.5
    assert after.state.min_opening_relaxed is True
    assert after.state.last_output_pct is None  # seeded from the valve instead (CTL-044)

    stale = RoomController()
    assert not stale.restore(snapshot, saved, saved + timedelta(hours=25))
    assert stale.state.integral_pct is None


def test_lasting_overshoot_lowers_the_correction() -> None:
    """Scenario: SCN-CTL-019"""
    clock = FakeTimeProvider(START)
    controller = RoomController()
    for _ in range(121):
        controller.step(inputs(target_c=21.5, room_c=22.8, feed_forward_pct=100.0), clock.now())
        clock.advance(timedelta(minutes=1))
    lowered = controller.state.integral_pct
    assert lowered is not None and lowered < -1.0

    for _ in range(120):
        controller.step(inputs(target_c=21.5, room_c=19.5, feed_forward_pct=100.0), clock.now())
        clock.advance(timedelta(minutes=1))
    assert controller.state.integral_pct == pytest.approx(lowered)


def test_window_open_from_the_start_returns_at_once() -> None:
    """Scenario: SCN-CTL-020"""
    clock = FakeTimeProvider(START)
    controller = RoomController()
    # After a restart the controller starts from the reported valve: closed by the window.
    controller.seed(0.0)
    for _ in range(30):
        window = controller.step(inputs(window_open=True), clock.now())
        clock.advance(timedelta(minutes=1))
    assert window.output_pct == 0.0
    assert window.limits == (Limit.WINDOW,)

    closed = controller.step(inputs(room_c=19.4, feed_forward_pct=60.0), clock.now())
    assert closed.output_pct == 69.0
    assert Limit.RATE_LIMIT not in closed.limits

    clock.advance(timedelta(minutes=1))
    later = controller.step(inputs(room_c=19.4, feed_forward_pct=90.0), clock.now())
    assert later.output_pct == pytest.approx(69.0, abs=1)
    assert Limit.RATE_LIMIT in later.limits


def test_safe_position_is_no_starting_point() -> None:
    """Scenario: SCN-CTL-021"""
    clock = FakeTimeProvider(START)
    controller = RoomController()
    warm = {"target_c": 19.5, "room_c": 21.0, "feed_forward_pct": 10.0}
    for _ in range(120):
        lowest = controller.step(inputs(**warm), clock.now())
        clock.advance(timedelta(minutes=1))
    assert lowest.output_pct < 40.0

    silent = controller.step(inputs(**{**warm, "safety": True}), clock.now())
    assert silent.output_pct == 40.0
    assert silent.limits == (Limit.SAFETY,)

    clock.advance(timedelta(minutes=1))
    back = controller.step(inputs(**warm), clock.now())
    assert back.output_pct == pytest.approx(lowest.output_pct, abs=1)
    assert Limit.RATE_LIMIT not in back.limits


def test_restart_continues_from_the_last_plan() -> None:
    """Scenario: SCN-CTL-022"""
    clock = FakeTimeProvider(START)
    before = RoomController()
    for _ in range(3):
        planned = before.step(inputs(feed_forward_pct=46.0), clock.now())
        clock.advance(timedelta(minutes=1))
    snapshot = before.snapshot()

    after = RoomController()
    assert after.restore(snapshot, clock.now(), clock.now())
    waiting = after.step(inputs(room_c=None, feed_forward_pct=None), clock.now())
    assert waiting.output_pct == planned.output_pct

    clock.advance(timedelta(minutes=1))
    # Low flow after the restart: the feed-forward alone would ask for 100 %.
    resumed = after.step(inputs(feed_forward_pct=100.0), clock.now())
    assert resumed.output_pct == pytest.approx(planned.output_pct, abs=1)
    assert Limit.RATE_LIMIT in resumed.limits


def test_window_does_not_lift_a_warm_room() -> None:
    """Scenario: SCN-CTL-023"""
    clock = FakeTimeProvider(START)
    controller = RoomController()
    assert controller.step(inputs(feed_forward_pct=60.0), clock.now()).output_pct == 60.0

    # The room gets warm while the feed-forward rises: the plan is held.
    clock.advance(timedelta(minutes=1))
    held = controller.step(inputs(room_c=20.6, feed_forward_pct=90.0), clock.now())
    assert held.output_pct == 60.0

    clock.advance(timedelta(minutes=1))
    assert controller.step(inputs(window_open=True), clock.now()).output_pct == 0.0

    # Window closed, room still too warm: back to the plan from before, not to 88 %.
    clock.advance(timedelta(minutes=1))
    after = controller.step(inputs(room_c=20.6, feed_forward_pct=90.0), clock.now())
    assert after.output_pct == 60.0
    assert Limit.HOLD_WHEN_WARM in after.limits

    # Once the room is below its target again, the window is no reason to ramp slowly.
    clock.advance(timedelta(minutes=1))
    assert controller.step(inputs(window_open=True), clock.now()).output_pct == 0.0
    clock.advance(timedelta(minutes=1))
    cold = controller.step(inputs(room_c=19.5, feed_forward_pct=90.0), clock.now())
    assert cold.output_pct > 90.0


def test_minimum_opening_returns_at_the_target() -> None:
    """Scenario: SCN-CTL-024"""
    clock = FakeTimeProvider(START)
    controller = RoomController()
    relaxed = controller.step(inputs(room_c=21.2, feed_forward_pct=30.0), clock.now())
    assert Limit.MIN_OPENING_RELAXED in relaxed.limits

    for room_c in (20.8, 20.3, 20.1):  # inside the dead band, still above the target
        clock.advance(timedelta(minutes=15))
        held = controller.step(inputs(room_c=room_c, feed_forward_pct=30.0), clock.now())
        assert held.output_pct < HEAT_PUMP.min_opening_pct

    clock.advance(timedelta(minutes=15))
    back = controller.step(inputs(room_c=20.0, feed_forward_pct=30.0), clock.now())
    assert back.output_pct == HEAT_PUMP.min_opening_pct  # at once, not ramped
    assert Limit.MIN_OPENING in back.limits


def test_room_below_target_never_gets_less_heat() -> None:
    """Scenario: SCN-CTL-025"""
    clock = FakeTimeProvider(START)
    controller = RoomController()
    first = controller.step(inputs(room_c=19.2, feed_forward_pct=70.0), clock.now())

    clock.advance(timedelta(minutes=15))
    held = controller.step(inputs(room_c=19.2, feed_forward_pct=48.0), clock.now())
    assert held.output_pct == first.output_pct  # 0.8 K too cold: no closing
    assert Limit.HOLD_WHEN_COLD in held.limits

    clock.advance(timedelta(minutes=15))
    near = controller.step(inputs(room_c=19.7, feed_forward_pct=48.0), clock.now())
    assert near.output_pct < held.output_pct  # near the target it may close early
    assert Limit.HOLD_WHEN_COLD not in near.limits


def test_rate_limit_counts_from_the_opening_point() -> None:
    """Scenario: SCN-HEAT-016"""
    clock = FakeTimeProvider(START)
    controller = RoomController()
    controller.seed(2.0)
    settings = ControllerSettings(
        min_opening_pct=0.0, dead_band_k=0.5, max_change_pct_per_30min=10.0, opening_point_pct=10.0
    )

    result = controller.step(
        inputs(room_c=19.0, feed_forward_pct=40.0, settings=settings), clock.now()
    )

    assert result.output_pct == pytest.approx(10.0, abs=0.5)
    assert Limit.RATE_LIMIT in result.limits
