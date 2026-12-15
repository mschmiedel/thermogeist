# SPDX-License-Identifier: MIT
"""House control settings, room window delays and base setpoints (CTL-014, RUL-052, OVR-012)."""

from __future__ import annotations

from typing import Any

from homeassistant.components.number import NumberDeviceClass, NumberEntity, NumberMode
from homeassistant.const import PERCENTAGE, EntityCategory, UnitOfTemperature, UnitOfTime
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import ThermogeistConfigEntry
from .const import ROOM_SETPOINT_MAX_C, ROOM_SETPOINT_MIN_C, ROOM_SETPOINT_STEP_C
from .core.profiles import LIMITS, WINDOW_SETTINGS, ControlSetting
from .core.target import CORRECTION_MAX_K
from .entity import HouseEntity, RoomEntity

KELVIN_DIFFERENCE = "K"

UNITS: dict[ControlSetting, str] = {
    ControlSetting.MIN_VALVE_OPENING: PERCENTAGE,
    ControlSetting.DEAD_BAND: KELVIN_DIFFERENCE,
    ControlSetting.MAX_VALVE_CHANGE: PERCENTAGE,
    ControlSetting.MAX_SETBACK: KELVIN_DIFFERENCE,
    ControlSetting.WINDOW_CLOSE_AFTER: UnitOfTime.SECONDS,
    ControlSetting.WINDOW_RESUME_AFTER: UnitOfTime.SECONDS,
    ControlSetting.VALVE_FLOW_AT_20: PERCENTAGE,
    ControlSetting.HOLIDAY_SETBACK: KELVIN_DIFFERENCE,
    ControlSetting.HOLIDAY_TARGET: UnitOfTemperature.CELSIUS,
    ControlSetting.HOLIDAY_FLOOR: UnitOfTemperature.CELSIUS,
    ControlSetting.HOLIDAY_PREHEAT: UnitOfTime.HOURS,
}


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ThermogeistConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    async_add_entities(ControlSettingNumber(entry, setting) for setting in ControlSetting)
    async_add_entities([HouseCorrectionNumber(entry)])
    for room_id, state in entry.runtime_data.rooms.items():
        if state.room.window_entities:
            async_add_entities(
                [RoomWindowNumber(entry, room_id, setting) for setting in WINDOW_SETTINGS],
                config_subentry_id=room_id,
            )
        async_add_entities([RoomBaseSetpointNumber(entry, room_id)], config_subentry_id=room_id)


class ControlSettingNumber(HouseEntity, NumberEntity):
    """Starts at the profile default; a value set here overrides it until reset."""

    _attr_entity_category = EntityCategory.CONFIG
    _attr_mode = NumberMode.BOX

    def __init__(self, entry: ThermogeistConfigEntry, setting: ControlSetting) -> None:
        super().__init__(entry, setting.value)
        self._setting = setting
        limits = LIMITS[setting]
        self._attr_native_min_value = limits.minimum
        self._attr_native_max_value = limits.maximum
        self._attr_native_step = limits.step
        self._attr_native_unit_of_measurement = UNITS[setting]

    @property
    def native_value(self) -> float:
        return self.runtime.settings()[self._setting].value

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return {"source": self.runtime.settings()[self._setting].source.value}

    async def async_set_native_value(self, value: float) -> None:
        await self.runtime.async_set_override(self._setting, value)


class HouseCorrectionNumber(HouseEntity, NumberEntity):
    """RUL-062: shifts every room; meant for automations (e.g. from the weather)."""

    _attr_mode = NumberMode.BOX
    _attr_native_min_value = -CORRECTION_MAX_K
    _attr_native_max_value = CORRECTION_MAX_K
    _attr_native_step = 0.5
    _attr_native_unit_of_measurement = UnitOfTemperature.KELVIN

    def __init__(self, entry: ThermogeistConfigEntry) -> None:
        super().__init__(entry, "temperature_correction")

    @property
    def native_value(self) -> float:
        return self.runtime.correction_k

    async def async_set_native_value(self, value: float) -> None:
        await self.runtime.async_set_correction(value)


class RoomBaseSetpointNumber(RoomEntity, NumberEntity):
    """OVR-012: what the room aims for without layers; automations write here."""

    _attr_mode = NumberMode.BOX
    _attr_native_min_value = ROOM_SETPOINT_MIN_C
    _attr_native_max_value = ROOM_SETPOINT_MAX_C
    _attr_native_step = ROOM_SETPOINT_STEP_C
    _attr_native_unit_of_measurement = UnitOfTemperature.CELSIUS
    _attr_device_class = NumberDeviceClass.TEMPERATURE

    def __init__(self, entry: ThermogeistConfigEntry, room_id: str) -> None:
        super().__init__(entry, room_id, "base_setpoint")

    @property
    def native_value(self) -> float:
        return self.room_state.user_setpoint_c

    async def async_set_native_value(self, value: float) -> None:
        await self.runtime.async_set_room_setpoint(self._room_id, value)


class RoomWindowNumber(RoomEntity, NumberEntity):
    """RUL-014: shows the house value until the room gets its own."""

    _attr_entity_category = EntityCategory.CONFIG
    _attr_mode = NumberMode.BOX

    def __init__(
        self, entry: ThermogeistConfigEntry, room_id: str, setting: ControlSetting
    ) -> None:
        super().__init__(entry, room_id, setting.value)
        self._setting = setting
        limits = LIMITS[setting]
        self._attr_native_min_value = limits.minimum
        self._attr_native_max_value = limits.maximum
        self._attr_native_step = limits.step
        self._attr_native_unit_of_measurement = UNITS[setting]

    @property
    def native_value(self) -> float:
        return self.runtime.window_setting(self._room_id, self._setting)[0]

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return {"source": self.runtime.window_setting(self._room_id, self._setting)[1]}

    async def async_set_native_value(self, value: float) -> None:
        await self.runtime.async_set_room_override(self._room_id, self._setting, value)
