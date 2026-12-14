# SPDX-License-Identifier: MIT
"""End of the holiday (spec RUL-050)."""

from __future__ import annotations

from datetime import datetime

from homeassistant.components.datetime import DateTimeEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import ThermogeistConfigEntry
from .entity import HouseEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ThermogeistConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    async_add_entities([HolidayUntil(entry)])


class HolidayUntil(HouseEntity, DateTimeEntity):
    """When the holiday ends; unknown means it lasts until the central mode is changed."""

    def __init__(self, entry: ThermogeistConfigEntry) -> None:
        super().__init__(entry, "holiday_until")

    @property
    def native_value(self) -> datetime | None:
        return self.runtime.holiday_until

    async def async_set_value(self, value: datetime) -> None:
        await self.runtime.async_set_holiday_until(value)
