# SPDX-License-Identifier: MIT
"""Windows of a room, heater problems and the holiday signal (RUL-010, RUL-014, RUL-058)."""

from __future__ import annotations

from typing import Any

from homeassistant.components.binary_sensor import BinarySensorDeviceClass, BinarySensorEntity
from homeassistant.const import STATE_ON
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import ThermogeistConfigEntry
from .core.decisions import ReasonCode
from .core.profiles import ControlSetting
from .entity import HeaterEntity, HouseEntity, RoomEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ThermogeistConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    async_add_entities([HolidaySetbackSensor(entry)])
    for room_id, state in entry.runtime_data.rooms.items():
        if state.room.window_entities:
            async_add_entities([RoomWindowSensor(entry, room_id)], config_subentry_id=room_id)
    for heater_id, heater in entry.runtime_data.heaters.items():
        if heater.stage_sensor:
            async_add_entities(
                [HeaterProblemSensor(entry, heater_id)], config_subentry_id=heater.room_id
            )


class HolidaySetbackSensor(HouseEntity, BinarySensorEntity):
    """RUL-058: lets an automation lower the heat generator while the holiday target applies."""

    def __init__(self, entry: ThermogeistConfigEntry) -> None:
        super().__init__(entry, "holiday_setback_active")

    @property
    def is_on(self) -> bool:
        return self.runtime.holiday_away()

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        runtime = self.runtime
        until = runtime.holiday_until
        preheat_from = runtime.holiday_preheat_from()
        return {
            "kind": runtime.holiday_kind.value,
            "setback_k": runtime.settings()[ControlSetting.HOLIDAY_SETBACK].value,
            "target_c": runtime.settings()[ControlSetting.HOLIDAY_TARGET].value,
            "until": until.isoformat() if until else None,
            "preheat_from": preheat_from.isoformat() if preheat_from else None,
        }


class HeaterProblemSensor(HeaterEntity, BinarySensorEntity):
    """ACT-064: on while the heater is switched on but its stage sensor says nothing runs."""

    _attr_device_class = BinarySensorDeviceClass.PROBLEM

    def __init__(self, entry: ThermogeistConfigEntry, heater_id: str) -> None:
        super().__init__(entry, heater_id, "heater_not_running")

    @property
    def is_on(self) -> bool:
        return self.runtime.heater_live[self._heater_id].fault


class RoomWindowSensor(RoomEntity, BinarySensorEntity):
    """On while any contact of the room is open; attributes say what Thermogeist does."""

    _attr_device_class = BinarySensorDeviceClass.WINDOW

    def __init__(self, entry: ThermogeistConfigEntry, room_id: str) -> None:
        super().__init__(entry, room_id, "windows")

    @property
    def is_on(self) -> bool:
        return any(
            (s := self.hass.states.get(entity)) is not None and s.state == STATE_ON
            for entity in self.room_state.room.window_entities
        )

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        decision = self.room_state.decision
        heating_paused = decision is not None and decision.code is ReasonCode.WINDOW_OPEN
        return {
            "contacts": {
                entity: (s.state if (s := self.hass.states.get(entity)) else None)
                for entity in self.room_state.room.window_entities
            },
            "heating_paused": heating_paused,
            "frost_guard": heating_paused and "frost_guard" in decision.params,
            "close_after_s": self.runtime.window_setting(
                self._room_id, ControlSetting.WINDOW_CLOSE_AFTER
            )[0],
            "resume_after_s": self.runtime.window_setting(
                self._room_id, ControlSetting.WINDOW_RESUME_AFTER
            )[0],
        }
