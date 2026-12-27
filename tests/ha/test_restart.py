# SPDX-License-Identifier: MIT
"""What entities show while Thermogeist starts (spec RUL-003, OVR-012)."""

from homeassistant.const import STATE_UNAVAILABLE
from homeassistant.core import Event, EventStateChangedData, HomeAssistant, State, callback
from pytest_homeassistant_custom_component.common import MockConfigEntry

from .conftest import HOUSE_WITH_LOAD, LIVING_ROOM, setup_house

CLIMATE = "climate.living_room"
MODE = "select.home_central_mode"
SETBACK_ACTIVE = "binary_sensor.home_holiday_setback_active"


async def states_during_restart(hass: HomeAssistant, entry: MockConfigEntry) -> list[State]:
    seen: list[State] = []

    @callback
    def record(event: Event[EventStateChangedData]) -> None:
        state = event.data["new_state"]
        if state is not None and state.state != STATE_UNAVAILABLE:
            seen.append(state)

    unsubscribe = hass.bus.async_listen("state_changed", record)
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    unsubscribe()
    return seen


def shown(seen: list[State]) -> set[float]:
    return {s.attributes["temperature"] for s in seen if s.entity_id == CLIMATE}


async def test_restart_during_holiday(
    hass: HomeAssistant, outdoor_sensor: str, room_sensor: str
) -> None:
    """Scenario: SCN-HOL-015"""
    entry = await setup_house(hass, HOUSE_WITH_LOAD, [LIVING_ROOM])
    await hass.services.async_call(
        "select", "select_option", {"entity_id": MODE, "option": "holiday"}, blocking=True
    )

    seen = await states_during_restart(hass, entry)
    assert entry.runtime_data.central_mode_loaded
    assert shown(seen) == {16.0}
    assert {s.state for s in seen if s.entity_id == SETBACK_ACTIVE} == {"on"}
    assert {s.state for s in seen if s.entity_id == MODE} == {"holiday"}

    await hass.services.async_call(
        "climate", "set_temperature", {"entity_id": CLIMATE, "temperature": 19.0}, blocking=True
    )
    assert shown(await states_during_restart(hass, entry)) == {19.0}
