# SPDX-License-Identifier: MIT
"""One climate entity per room: room temperature and what applies now (spec OVR-012, OVR-003)."""

from __future__ import annotations

from typing import Any

from homeassistant.components.climate import (
    ClimateEntity,
    ClimateEntityFeature,
    HVACMode,
)
from homeassistant.const import ATTR_TEMPERATURE, UnitOfTemperature
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import ThermogeistConfigEntry
from .const import ROOM_SETPOINT_MAX_C, ROOM_SETPOINT_MIN_C, ROOM_SETPOINT_STEP_C
from .core.decisions import OverrideSource, chain_attributes
from .entity import RoomEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ThermogeistConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    for room_id in entry.runtime_data.rooms:
        async_add_entities([RoomClimate(entry, room_id)], config_subentry_id=room_id)


class RoomClimate(RoomEntity, ClimateEntity):
    """The entity people and voice assistants use to set a room's temperature."""

    _attr_name = None
    _attr_hvac_mode = HVACMode.HEAT
    _attr_supported_features = ClimateEntityFeature.TARGET_TEMPERATURE
    _attr_temperature_unit = UnitOfTemperature.CELSIUS
    _attr_min_temp = ROOM_SETPOINT_MIN_C
    _attr_max_temp = ROOM_SETPOINT_MAX_C
    _attr_target_temperature_step = ROOM_SETPOINT_STEP_C

    def __init__(self, entry: ThermogeistConfigEntry, room_id: str) -> None:
        super().__init__(entry, room_id, "room")
        self._attr_hvac_modes = [HVACMode.HEAT]

    @property
    def current_temperature(self) -> float | None:
        return self.room_state.current_temperature_c

    @property
    def target_temperature(self) -> float:
        """OVR-012: what the plan gives right now: base, layers and override."""
        plan = self.room_state.target_plan
        if self.room_state.override is not None:
            return self.room_state.override.value_c
        return plan.chain.target_c if plan else self.room_state.user_setpoint_c

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """RUL-056, RUL-061: what applies right now and how it came about."""
        decision = self.room_state.decision
        override = self.room_state.override
        plan = self.room_state.target_plan
        until = plan.next_change if plan else None
        return {
            "effective_target": decision.target_setpoint_c if decision else None,
            "active_reason": decision.code.value if decision else None,
            **chain_attributes(decision),
            "base_setpoint": self.room_state.user_setpoint_c,
            "override": override.value_c if override else None,
            "override_until": until.isoformat() if override and until else None,
        }

    async def async_set_temperature(self, **kwargs: Any) -> None:
        """OVR-003, OVR-011: an override; RUL-063: not from automations during the holiday."""
        if (temperature := kwargs.get(ATTR_TEMPERATURE)) is None:
            return
        value = float(temperature)
        automation = self.runtime.automations.name_of(self._context)
        if automation is not None and await self.runtime.async_ignore_automation(
            self._room_id, value, automation
        ):
            return
        await self.runtime.async_set_manual_override(
            self._room_id, value, OverrideSource.HA, "Home Assistant"
        )

    async def async_set_hvac_mode(self, hvac_mode: HVACMode) -> None:
        """Only heating is supported; the house central mode switches rooms off."""
