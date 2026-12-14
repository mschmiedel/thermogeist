# SPDX-License-Identifier: MIT
"""Overrides until the next change (spec OVR-003, OVR-011, OVR-012)."""

from homeassistant.core import HomeAssistant
from pytest_homeassistant_custom_component.common import async_capture_events

from .conftest import HOUSE_WITH_LOAD, LIVING_ROOM, setup_house

CLIMATE = "climate.living_room"
BASE = "number.living_room_base_setpoint"
END = "button.living_room_end_override"
REASON = "sensor.living_room_active_reason"


async def set_card(hass: HomeAssistant, value: float) -> None:
    await hass.services.async_call(
        "climate", "set_temperature", {"entity_id": CLIMATE, "temperature": value}, blocking=True
    )
    await hass.async_block_till_done()


def messages(events: list) -> list[str]:
    return [e.data["message"] for e in events]


async def test_card_sets_an_override(
    hass: HomeAssistant, outdoor_sensor: str, room_sensor: str
) -> None:
    """Scenario: SCN-OVR-003"""
    await setup_house(hass, HOUSE_WITH_LOAD, [LIVING_ROOM])
    logbook = async_capture_events(hass, "logbook_entry")
    assert hass.states.get(END).state == "unavailable"

    await set_card(hass, 22.0)
    climate = hass.states.get(CLIMATE).attributes
    assert climate["temperature"] == 22.0
    assert climate["override"] == 22.0
    assert climate["base_setpoint"] == 20.0
    assert float(hass.states.get(BASE).state) == 20.0
    assert hass.states.get(REASON).state == "manual_override"
    assert hass.states.get(REASON).attributes["source"] == "ha"
    assert any("22.0 °C on Home Assistant" in m for m in messages(logbook))
    assert hass.states.get(END).state != "unavailable"

    await hass.services.async_call("button", "press", {"entity_id": END}, blocking=True)
    await hass.async_block_till_done()
    assert hass.states.get(CLIMATE).attributes["temperature"] == 20.0
    assert hass.states.get(REASON).state == "setpoint"
    assert any("ended by hand" in m for m in messages(logbook))
    assert hass.states.get(END).state == "unavailable"

    await set_card(hass, 22.0)
    await set_card(hass, 20.0)
    assert hass.states.get(REASON).state == "setpoint"
    assert any("set back to the planned value" in m for m in messages(logbook))


async def test_base_change_ends_override(
    hass: HomeAssistant, outdoor_sensor: str, room_sensor: str
) -> None:
    """Scenario: SCN-OVR-004"""
    await setup_house(hass, HOUSE_WITH_LOAD, [LIVING_ROOM])
    await set_card(hass, 22.0)
    logbook = async_capture_events(hass, "logbook_entry")

    await hass.services.async_call(
        "number", "set_value", {"entity_id": BASE, "value": 21.0}, blocking=True
    )
    await hass.async_block_till_done()

    assert hass.states.get(REASON).state == "setpoint"
    assert hass.states.get(CLIMATE).attributes["temperature"] == 21.0
    assert any("the plan changed" in m for m in messages(logbook))


async def test_override_survives_restart(
    hass: HomeAssistant, outdoor_sensor: str, room_sensor: str, hass_storage: dict
) -> None:
    """Scenario: SCN-OVR-005"""
    entry = await setup_house(hass, HOUSE_WITH_LOAD, [LIVING_ROOM])
    await set_card(hass, 22.0)

    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    assert hass.states.get(REASON).state == "manual_override"
    assert hass.states.get(CLIMATE).attributes["temperature"] == 22.0

    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()
    room_id = next(iter(entry.subentries))
    stored = hass_storage[f"thermogeist.{entry.entry_id}"]["data"]
    stored.pop("manual_overrides", None)
    stored["holiday"] = {"until": None, "manual": {room_id: 18.0}}
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert hass.states.get(REASON).state == "manual_override"
    assert hass.states.get(CLIMATE).attributes["temperature"] == 18.0
