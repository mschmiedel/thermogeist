# SPDX-License-Identifier: MIT
"""Holiday: a deeper setback for several days, heating up in time (spec RUL-050 to RUL-057)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
from enum import StrEnum

from .target import Layer, LayerKind, LayerSource

# RUL-052: a holiday lasts days and the house heats up in time before the end, so the 2 K limit
# of the heat-pump profile for short setbacks does not apply.
HOLIDAY_SETBACK_K = 4.0
HOLIDAY_SETBACK_MAX_K = 8.0
# RUL-051: below about 15 °C cold outer walls get damp; the frost protection only prevents frost.
HOLIDAY_FLOOR_C = 15.0
HOLIDAY_FLOOR_MAX_C = 20.0
HOLIDAY_PREHEAT_MAX_H = 72.0
# RUL-052, RUL-059: holiday type "set to": 4 K below a common 20 °C, like the default setback.
HOLIDAY_TARGET_C = 16.0
HOLIDAY_TARGET_MAX_C = 20.0


class HolidayKind(StrEnum):
    """RUL-059: lower every room by the setback, or set all to one temperature."""

    SHIFT = "shift"
    SET = "set"


class HolidayPhase(StrEnum):
    """Where a holiday stands at a given moment."""

    AWAY = "away"
    PREHEAT = "preheat"
    OVER = "over"


@dataclass(frozen=True, slots=True)
class Holiday:
    """The effective holiday settings while the central mode is ``holiday``."""

    until: datetime | None
    setback_k: float
    floor_c: float
    preheat: timedelta
    kind: HolidayKind = HolidayKind.SHIFT
    target_c: float = HOLIDAY_TARGET_C

    def preheat_from(self) -> datetime | None:
        """RUL-053: when heating up starts; None without an end."""
        return None if self.until is None else self.until - self.preheat

    def phase(self, now: datetime) -> HolidayPhase:
        if self.until is None:
            return HolidayPhase.AWAY
        if now >= self.until:
            return HolidayPhase.OVER
        if now >= self.until - self.preheat:
            return HolidayPhase.PREHEAT
        return HolidayPhase.AWAY


def holiday_layers(base_c: float, holiday: Holiday) -> tuple[Layer, ...]:
    """RUL-051, RUL-060: lower by the setback or set to the holiday temperature, then the limits."""
    if holiday.kind is HolidayKind.SET:
        first = Layer(LayerSource.HOLIDAY, LayerKind.SET, holiday.target_c)
    else:
        first = Layer(LayerSource.HOLIDAY, LayerKind.SHIFT, -holiday.setback_k)
    return (
        first,
        Layer(LayerSource.FLOOR, LayerKind.MIN, holiday.floor_c),
        Layer(LayerSource.OWN_SETPOINT, LayerKind.MAX, base_c),
    )
