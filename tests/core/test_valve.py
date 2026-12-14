# SPDX-License-Identifier: MIT
"""Valve characteristic: stroke to flow, flow to heat (spec CTL-036)."""

import pytest

from custom_components.thermogeist.core.controller import feed_forward_pct
from custom_components.thermogeist.core.output import (
    RadiatorInput,
    ValveSource,
    estimate_room_output,
    output_at_valve_w,
    room_opening_point_pct,
)
from custom_components.thermogeist.core.radiator import available_output_w
from custom_components.thermogeist.core.valve import (
    DEFAULT_FLOW_AT_REFERENCE_PCT,
    dead_zone,
    flow_share,
    heat_share_at_flow,
    heat_share_at_valve,
    minimum_opening_pct,
    position_for_opening_point,
    valve_for_flow_share,
    valve_for_heat_share,
)


def test_flow_follows_the_house_setting() -> None:
    """Scenario: SCN-HEAT-010"""
    assert DEFAULT_FLOW_AT_REFERENCE_PCT == 30.0
    assert flow_share(10.0) == 0.0
    assert flow_share(20.0) == pytest.approx(0.30)
    assert flow_share(20.0, 50.0) == pytest.approx(0.50)
    assert flow_share(100.0) == 1.0
    assert flow_share(20.0, 12.0) < flow_share(20.0) < flow_share(20.0, 50.0)
    for valve in (15.0, 20.0, 40.0, 70.0):
        assert valve_for_flow_share(flow_share(valve, 50.0), 50.0) == pytest.approx(valve)


def test_half_the_water_still_gives_most_of_the_heat() -> None:
    """Scenario: SCN-HEAT-011"""
    # Field finding: heat pump circuit at 36.9 °C flow and 4.6 K spread.
    assert heat_share_at_flow(0.5, 36.9, 20.0, 4.6) == pytest.approx(0.84, abs=0.01)
    assert heat_share_at_flow(1.0, 36.9, 20.0, 4.6) == 1.0
    assert heat_share_at_flow(0.0, 36.9, 20.0, 4.6) == 0.0
    assert heat_share_at_flow(0.5, 19.0, 20.0, 4.6) == 0.0
    shares = [heat_share_at_flow(f / 10, 36.9, 20.0, 4.6) for f in range(1, 10)]
    assert shares == sorted(shares)
    assert all(heat > flow / 10 for flow, heat in enumerate(shares, start=1))


def test_feed_forward_and_estimate_use_the_same_curve() -> None:
    """Scenario: SCN-HEAT-012"""
    assert heat_share_at_valve(10.0, 40.0, 20.0) == 0.0
    assert heat_share_at_valve(20.0, 40.0, 20.0) == pytest.approx(0.70, abs=0.01)
    assert heat_share_at_valve(20.0, 40.0, 20.0, flow_at_20_pct=50.0) > 0.8
    for share in (0.2, 0.5, 0.8, 0.95):
        valve = valve_for_heat_share(share, 40.0, 20.0)
        assert heat_share_at_valve(valve, 40.0, 20.0) == pytest.approx(share, abs=1e-6)
    assert valve_for_heat_share(0.0, 40.0, 20.0) == 0.0
    assert valve_for_heat_share(1.0, 40.0, 20.0) == 100.0


def test_own_opening_point_shifts_the_curve() -> None:
    """Scenario: SCN-HEAT-013"""
    assert heat_share_at_valve(10.0, 40.0, 20.0) == 0.0
    lukewarm = heat_share_at_valve(10.0, 40.0, 20.0, opening_point_pct=7.0)
    assert 0.0 < lukewarm < 0.6
    assert heat_share_at_valve(5.0, 40.0, 20.0, opening_point_pct=7.0) == 0.0
    assert heat_share_at_valve(100.0, 40.0, 20.0, opening_point_pct=7.0) == 1.0

    reported = ValveSource.REPORTED
    estimate = estimate_room_output(
        [
            RadiatorInput("default", 400.0, 10.0, reported),
            RadiatorInput("early", 400.0, 10.0, reported, opening_point_pct=7.0),
        ],
        40.0,
        20.0,
        None,
    )
    default, early = estimate.radiators
    assert default.output_w == 0.0
    assert early.output_w is not None and early.output_w > 0.0
    assert (default.opening_point_pct, default.opening_point_source) == (10.0, "default")
    assert (early.opening_point_pct, early.opening_point_source) == (7.0, "entered")

    room = [
        RadiatorInput("a", 300.0, None, None, opening_point_pct=5.0),
        RadiatorInput("b", 100.0, None, None),
    ]
    mean = room_opening_point_pct(room)
    assert mean == pytest.approx(6.25)
    planned = feed_forward_pct(60.0, 400.0, 40.0, 20.0, opening_point_pct=mean)
    assert planned is not None
    assert planned < feed_forward_pct(60.0, 400.0, 40.0, 20.0)
    available = available_output_w(400.0, 40.0, 20.0)
    assert output_at_valve_w(
        planned, available, 40.0, 20.0, opening_point_pct=mean
    ) == pytest.approx(60.0, abs=0.1)


def test_position_per_thermostat_and_dead_zone() -> None:
    """Scenario: SCN-HEAT-015"""
    for own in (7.0, 10.0):
        assert position_for_opening_point(8.5, 8.5, own) == pytest.approx(own)
        assert position_for_opening_point(100.0, 8.5, own) == 100.0
        assert position_for_opening_point(0.0, 8.5, own) == 0.0
    assert position_for_opening_point(30.0, 8.5, 7.0) < position_for_opening_point(30.0, 8.5, 10.0)

    assert dead_zone(10.0, 10.0, closed=True) == (0.0, True)
    assert dead_zone(11.0, 10.0, closed=True) == (0.0, True)
    assert dead_zone(12.0, 10.0, closed=True) == (12.0, False)
    assert dead_zone(15.0, 10.0, closed=True) == (15.0, False)
    assert dead_zone(11.0, 10.0, closed=False) == (11.0, False)
    assert dead_zone(10.0, 10.0, closed=False) == (0.0, True)

    assert minimum_opening_pct(7.0, 10.0) == 17.0
    assert minimum_opening_pct(10.0, 10.0) == 20.0
    assert minimum_opening_pct(7.0, 0.0) == 7.0
    assert dead_zone(minimum_opening_pct(10.0, 0.0), 10.0, closed=False) == (0.0, True)
