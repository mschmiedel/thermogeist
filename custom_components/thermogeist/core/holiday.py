# SPDX-License-Identifier: MIT
"""Holiday: a deeper setback for several days, heating up in time (spec RUL-050 to RUL-057)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
from enum import StrEnum

# RUL-052: a holiday lasts days and the house heats up in time before the end, so the 2 K limit
# of the heat-pump profile for short setbacks does not apply.
HOLIDAY_SETBACK_K = 4.0
HOLIDAY_SETBACK_MAX_K = 8.0
# RUL-051: below about 15 °C cold outer walls get damp; the frost protection only prevents frost.
HOLIDAY_FLOOR_C = 15.0
HOLIDAY_FLOOR_MAX_C = 20.0
HOLIDAY_PREHEAT_MAX_H = 72.0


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


def holiday_target_c(setpoint_c: float, setback_k: float, floor_c: float) -> float:
    """RUL-051: setpoint minus setback, not below the floor, never above the own setpoint."""
    return min(setpoint_c, max(setpoint_c - setback_k, floor_c))
