# SPDX-License-Identifier: MIT
"""Central mode and holiday type of the house (spec RUL-003, RUL-005, RUL-059)."""

from __future__ import annotations

from homeassistant.components.select import SelectEntity
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.restore_state import RestoreEntity

from . import ThermogeistConfigEntry
from .core.holiday import HolidayKind
from .core.house import CentralMode
from .entity import HouseEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ThermogeistConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    async_add_entities([CentralModeSelect(entry), HolidayKindSelect(entry)])


class CentralModeSelect(HouseEntity, SelectEntity, RestoreEntity):
    """Auto / stop / frost protection / holiday for the whole house. Survives restarts."""

    def __init__(self, entry: ThermogeistConfigEntry) -> None:
        super().__init__(entry, "central_mode")
        self._attr_options = [mode.value for mode in CentralMode]

    @property
    def current_option(self) -> str:
        return self.runtime.central_mode.value

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        if self.runtime.central_mode_loaded:
            return
        # RUL-003: versions up to 0.32.1 kept the mode only in Home Assistant's state cache.
        last = await self.async_get_last_state()
        if last is not None and last.state in self._attr_options:
            self.runtime.set_central_mode(CentralMode(last.state), restored=True)

    async def async_select_option(self, option: str) -> None:
        self.runtime.set_central_mode(CentralMode(option))


class HolidayKindSelect(HouseEntity, SelectEntity):
    """RUL-059: lower every room by the setback, or set all to the holiday temperature."""

    _attr_entity_category = EntityCategory.CONFIG

    def __init__(self, entry: ThermogeistConfigEntry) -> None:
        super().__init__(entry, "holiday_kind")
        self._attr_options = [kind.value for kind in HolidayKind]

    @property
    def current_option(self) -> str:
        return self.runtime.holiday_kind.value

    async def async_select_option(self, option: str) -> None:
        await self.runtime.async_set_holiday_kind(HolidayKind(option))
