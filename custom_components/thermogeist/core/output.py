# SPDX-License-Identifier: MIT
"""Estimated heat output of a room's radiators right now (spec MDL-013)."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum

from .radiator import available_output_w
from .valve import (
    DEFAULT_FLOW_AT_REFERENCE_PCT,
    TYPICAL_OPENING_POINT_PCT,
    clamp_opening_point,
    heat_share_at_valve,
)


class ValveSource(StrEnum):
    REPORTED = "reported"
    """The thermostat reports its valve position."""
    DERIVED = "derived"
    """From the device's opening and closing positions and whether it heats (ACT-016)."""
    PLANNED = "planned"
    """Thermogeist sets the valve itself; the planned position is what the valve does."""


class OpeningPointSource(StrEnum):
    """CTL-024: where a thermostat's opening point comes from."""

    DEFAULT = "default"
    ENTERED = "entered"


@dataclass(frozen=True, slots=True)
class RadiatorInput:
    name: str
    rated_output_w: float | None
    valve_pct: float | None
    valve_source: ValveSource | None
    opening_point_pct: float | None = None
    """CTL-024: entered in the thermostat dialog; None = the typical opening point."""

    @property
    def opening_point(self) -> tuple[float, OpeningPointSource]:
        if self.opening_point_pct is None:
            return TYPICAL_OPENING_POINT_PCT, OpeningPointSource.DEFAULT
        return clamp_opening_point(self.opening_point_pct), OpeningPointSource.ENTERED


@dataclass(frozen=True, slots=True)
class RadiatorOutput:
    name: str
    output_w: float | None
    max_output_w: float | None
    valve_pct: float | None
    valve_source: ValveSource | None
    stage: int | None = None
    """ACT-065: for heaters with stages, the stage the output belongs to."""
    opening_point_pct: float | None = None
    opening_point_source: OpeningPointSource | None = None


@dataclass(frozen=True, slots=True)
class OutputEstimate:
    output_w: float | None
    """None as soon as one radiator cannot be estimated (see ``missing``)."""
    max_output_w: float | None
    """All radiators fully open."""
    radiators: tuple[RadiatorOutput, ...] = ()
    missing: tuple[str, ...] = field(default_factory=tuple)


def output_at_valve_w(
    valve_pct: float,
    available_w: float,
    flow_c: float,
    room_c: float,
    spread_k: float | None = None,
    flow_at_20_pct: float = DEFAULT_FLOW_AT_REFERENCE_PCT,
    opening_point_pct: float = TYPICAL_OPENING_POINT_PCT,
) -> float:
    """The valve characteristic of the feed-forward, forwards (CTL-036).

    Below the opening point no water flows; above it the flow rises quickly, and the radiator
    gives most of its heat already with part of the flow.
    """
    if available_w <= 0:
        return 0.0
    return available_w * heat_share_at_valve(
        valve_pct, flow_c, room_c, spread_k, flow_at_20_pct, opening_point_pct
    )


def room_opening_point_pct(radiators: list[RadiatorInput]) -> float:
    """CTL-024: one valve position for all valves of a room, so the feed-forward uses the mean
    opening point weighted by rated output (plain mean while outputs are unknown)."""
    if not radiators:
        return TYPICAL_OPENING_POINT_PCT
    points = [r.opening_point[0] for r in radiators]
    weights = [r.rated_output_w or 0.0 for r in radiators]
    if sum(weights) <= 0:
        return sum(points) / len(points)
    return sum(p * w for p, w in zip(points, weights, strict=True)) / sum(weights)


def estimate_room_output(
    radiators: list[RadiatorInput],
    flow_c: float | None,
    room_c: float | None,
    spread_k: float | None,
    flow_at_20_pct: float = DEFAULT_FLOW_AT_REFERENCE_PCT,
) -> OutputEstimate:
    """MDL-013: what the radiators give now, from rated output, temperatures and valve."""
    missing: list[str] = []
    if flow_c is None:
        missing.append("flow_temperature")
    if room_c is None:
        missing.append("room_temperature")
    results: list[RadiatorOutput] = []
    for radiator in radiators:
        available = None
        if radiator.rated_output_w and flow_c is not None and room_c is not None:
            available = available_output_w(radiator.rated_output_w, flow_c, room_c, spread_k)
        opening, opening_source = radiator.opening_point
        output = None
        if available is not None and radiator.valve_pct is not None:
            assert flow_c is not None and room_c is not None
            output = output_at_valve_w(
                radiator.valve_pct, available, flow_c, room_c, spread_k, flow_at_20_pct, opening
            )
        results.append(
            RadiatorOutput(
                radiator.name,
                output,
                available,
                radiator.valve_pct,
                radiator.valve_source,
                opening_point_pct=opening,
                opening_point_source=opening_source,
            )
        )
    if any(not r.rated_output_w for r in radiators):
        missing.append("radiator_output")
    if any(r.valve_pct is None for r in radiators):
        missing.append("valve_position")
    complete = bool(results) and not missing
    maxima = [r.max_output_w for r in results]
    return OutputEstimate(
        output_w=sum(r.output_w or 0.0 for r in results) if complete else None,
        max_output_w=(
            sum(m for m in maxima if m is not None)
            if maxima and all(m is not None for m in maxima)
            else None
        ),
        radiators=tuple(results),
        missing=tuple(missing),
    )


@dataclass(frozen=True, slots=True)
class RoomBalanceInput:
    name: str
    demand_w: float | None
    radiators_w: float | None
    """None when the radiators cannot be estimated (or the room has none)."""
    devices_w: float | None


@dataclass(frozen=True, slots=True)
class HouseBalance:
    demand_w: float | None
    radiators_w: float | None
    devices_w: float | None
    rooms: int
    rooms_without_estimate: tuple[str, ...]


def house_balance(rooms: list[RoomBalanceInput]) -> HouseBalance:
    """MDL-052 to MDL-054: what the rooms need and get right now, over the same rooms."""
    counted = [r for r in rooms if r.radiators_w is not None]
    demands = [r.demand_w for r in counted if r.demand_w is not None]
    return HouseBalance(
        demand_w=sum(demands) if demands else None,
        radiators_w=sum(r.radiators_w or 0.0 for r in counted) if counted else None,
        devices_w=sum(r.devices_w or 0.0 for r in counted) if counted else None,
        rooms=len(counted),
        rooms_without_estimate=tuple(r.name for r in rooms if r.radiators_w is None),
    )
