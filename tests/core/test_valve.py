# SPDX-License-Identifier: MIT
"""Valve characteristic: stroke to flow, flow to heat (spec CTL-036)."""

import pytest

from custom_components.thermogeist.core.valve import (
    DEFAULT_FLOW_AT_REFERENCE_PCT,
    flow_share,
    heat_share_at_flow,
    heat_share_at_valve,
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
