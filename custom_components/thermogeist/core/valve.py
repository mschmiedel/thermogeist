# SPDX-License-Identifier: MIT
"""Valve characteristic: from valve position to heat output and back (spec CTL-036).

Two physical steps. The stroke sets the water flow; the flow sets the heat output. The first
step depends on the valve and is assumed (learned later, LRN-003). The second is the radiator
equation and follows the current flow, room temperature and spread on its own.
"""

from __future__ import annotations

import math

from .radiator import DEFAULT_SPREAD_K, RADIATOR_EXPONENT

FULL_PCT = 100.0
# CTL-036: below this valve position practically no water flows.
TYPICAL_OPENING_POINT_PCT = 10.0
# CTL-024: range for a thermostat's own opening point. Valves that open later than 20 % would
# need a calibration (CAL-005) rather than a guess.
MIN_OPENING_POINT_PCT = 0.0
MAX_OPENING_POINT_PCT = 20.0
# CTL-025: a valve closed in the dead zone opens again only this far above its opening point, so
# a plan hovering at the opening point does not switch it between 0 and the opening point.
DEAD_ZONE_REOPEN_PCT = 2.0
# CTL-036: valve inserts release much of the flow in the first millimetres of lift, more so with
# a presetting (quick opening): flow share = 1 - (1 - stroke)^k. The house setting says which
# share of the full flow passes at 20 % valve position; k follows from that point.
REFERENCE_STROKE_PCT = 20.0
_REFERENCE_STROKE = (REFERENCE_STROKE_PCT - TYPICAL_OPENING_POINT_PCT) / (
    FULL_PCT - TYPICAL_OPENING_POINT_PCT
)
# A valve whose flow simply follows its stroke would pass 11 % at 20 %; the setting starts just
# above it (k = 1 would be exactly linear).
MIN_FLOW_AT_REFERENCE_PCT = 12.0
MAX_FLOW_AT_REFERENCE_PCT = 90.0
# Default between a linear valve and the field finding of 50 %: valves differ, and a too strong
# assumption leaves rooms cold, which the slow correction only fixes over hours.
DEFAULT_FLOW_AT_REFERENCE_PCT = 30.0
# LRN-036: part of the learning key; a new characteristic makes old observations meaningless.
VALVE_CHARACTERISTIC_VERSION = 2
# The spread at full flow may not reach the room temperature (the return would be below it).
MAX_SPREAD_SHARE_OF_EXCESS = 0.9
_ITERATIONS = 60


def flow_shape(flow_at_20_pct: float) -> float:
    """The exponent k that gives ``flow_at_20_pct`` at 20 % valve position."""
    flow = min(MAX_FLOW_AT_REFERENCE_PCT, max(MIN_FLOW_AT_REFERENCE_PCT, flow_at_20_pct)) / FULL_PCT
    return math.log(1 - flow) / math.log(1 - _REFERENCE_STROKE)


def clamp_opening_point(opening_point_pct: float) -> float:
    return min(MAX_OPENING_POINT_PCT, max(MIN_OPENING_POINT_PCT, opening_point_pct))


def flow_share(
    valve_pct: float,
    flow_at_20_pct: float = DEFAULT_FLOW_AT_REFERENCE_PCT,
    opening_point_pct: float = TYPICAL_OPENING_POINT_PCT,
) -> float:
    """CTL-036 step 1: share of the full water flow at this valve position.

    CTL-024: a thermostat's own opening point shifts the curve; its shape stays.
    """
    opening = clamp_opening_point(opening_point_pct)
    if valve_pct <= opening:
        return 0.0
    stroke = (min(FULL_PCT, valve_pct) - opening) / (FULL_PCT - opening)
    return 1 - (1 - stroke) ** flow_shape(flow_at_20_pct)


def valve_for_flow_share(
    share: float,
    flow_at_20_pct: float = DEFAULT_FLOW_AT_REFERENCE_PCT,
    opening_point_pct: float = TYPICAL_OPENING_POINT_PCT,
) -> float:
    """Inverse of ``flow_share``: the valve position that lets this share of the flow pass."""
    if share <= 0:
        return 0.0
    if share >= 1:
        return FULL_PCT
    opening = clamp_opening_point(opening_point_pct)
    stroke = 1 - (1 - share) ** (1 / flow_shape(flow_at_20_pct))
    return opening + (FULL_PCT - opening) * stroke


def _log_mean_excess(flow_c: float, return_c: float, room_c: float) -> float:
    hot, cold = flow_c - room_c, return_c - room_c
    if cold <= 0:
        # Water cooled down to the room: it gives off nothing more on the way back.
        return 0.0
    if abs(hot - cold) < 1e-9:
        return hot
    return (hot - cold) / math.log(hot / cold)


def heat_share_at_flow(
    share: float, flow_c: float, room_c: float, spread_k: float | None = None
) -> float:
    """CTL-036 step 2: share of the full output the radiator gives with this share of the flow.

    With less water, the water cools more inside the radiator, so the output falls much less
    than the flow. Solved from: heat carried by the water = heat given off by the radiator
    (EN 442, logarithmic mean excess temperature).
    """
    if share <= 0:
        return 0.0
    if share >= 1:
        return 1.0
    excess = flow_c - room_c
    if excess <= 0:
        return 0.0
    spread = min(
        DEFAULT_SPREAD_K if spread_k is None else spread_k, excess * MAX_SPREAD_SHARE_OF_EXCESS
    )
    full = _log_mean_excess(flow_c, flow_c - spread, room_c) ** RADIATOR_EXPONENT
    # The return lies between the room and the flow; bisect for the balance.
    low, high = room_c, flow_c
    for _ in range(_ITERATIONS):
        return_c = (low + high) / 2
        carried = share * (flow_c - return_c) / spread
        given = _log_mean_excess(flow_c, return_c, room_c) ** RADIATOR_EXPONENT / full
        if carried > given:
            low = return_c
        else:
            high = return_c
    return share * (flow_c - (low + high) / 2) / spread


def heat_share_at_valve(
    valve_pct: float,
    flow_c: float,
    room_c: float,
    spread_k: float | None = None,
    flow_at_20_pct: float = DEFAULT_FLOW_AT_REFERENCE_PCT,
    opening_point_pct: float = TYPICAL_OPENING_POINT_PCT,
) -> float:
    """CTL-036: share of the fully open output at this valve position."""
    share = flow_share(valve_pct, flow_at_20_pct, opening_point_pct)
    return heat_share_at_flow(share, flow_c, room_c, spread_k)


def valve_for_heat_share(
    heat_share: float,
    flow_c: float,
    room_c: float,
    spread_k: float | None = None,
    flow_at_20_pct: float = DEFAULT_FLOW_AT_REFERENCE_PCT,
    opening_point_pct: float = TYPICAL_OPENING_POINT_PCT,
) -> float:
    """CTL-036, the other way round: the valve position that gives this share of the output."""
    if heat_share <= 0:
        return 0.0
    if heat_share >= 1:
        return FULL_PCT
    low, high = 0.0, 1.0
    for _ in range(_ITERATIONS):
        share = (low + high) / 2
        if heat_share_at_flow(share, flow_c, room_c, spread_k) < heat_share:
            low = share
        else:
            high = share
    return valve_for_flow_share(high, flow_at_20_pct, opening_point_pct)


def position_for_opening_point(
    room_pct: float, room_opening_pct: float, own_opening_pct: float
) -> float:
    """CTL-024: the room's position translated so this valve passes the same share of flow."""
    room = clamp_opening_point(room_opening_pct)
    own = clamp_opening_point(own_opening_pct)
    if room_pct >= FULL_PCT:
        return FULL_PCT
    if room_pct <= room:
        # No flow either way; keep the order of positions below the opening point.
        return room_pct * own / room if room > 0 else 0.0
    own_pct = own + (room_pct - room) * (FULL_PCT - own) / (FULL_PCT - room)
    return max(0.0, min(FULL_PCT, own_pct))


def dead_zone(position_pct: float, opening_point_pct: float, closed: bool) -> tuple[float, bool]:
    """CTL-025: no position between 0 and the opening point; returns (position, closed).

    At or below the opening point the valve closes fully; once closed it opens again only
    ``DEAD_ZONE_REOPEN_PCT`` above it.
    """
    opening = clamp_opening_point(opening_point_pct)
    if position_pct <= opening:
        return 0.0, True
    if closed and position_pct < opening + DEAD_ZONE_REOPEN_PCT:
        return 0.0, True
    return position_pct, False


def minimum_opening_pct(opening_point_pct: float, above_pct: float) -> float:
    """CTL-026: the minimum opening is a distance above the valve's opening point."""
    return min(FULL_PCT, clamp_opening_point(opening_point_pct) + max(0.0, above_pct))
