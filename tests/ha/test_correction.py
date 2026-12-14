# SPDX-License-Identifier: MIT
"""House correction and holiday type in Home Assistant (spec RUL-059, RUL-062)."""

from homeassistant.core import HomeAssistant
from pytest_homeassistant_custom_component.common import async_capture_events

from .conftest import HOUSE_WITH_LOAD, LIVING_ROOM, setup_house

CORRECTION = "number.home_temperature_correction"
HOLIDAY_KIND = "select.home_holiday_type"
HOLIDAY_TARGET = "number.home_holiday_temperature"
MODE = "select.home_central_mode"
SETBACK_ACTIVE = "binary_sensor.home_holiday_setback_active"
CLIMATE = "climate.living_room"
REASON = "sensor.living_room_active_reason"
TARGET = "sensor.living_room_target_temperature"


async def call(hass: HomeAssistant, domain: str, service: str, entity_id: str, **data: object):
    await hass.services.async_call(domain, service, {"entity_id": entity_id, **data}, blocking=True)
    await hass.async_block_till_done()


async def reload(hass: HomeAssistant, entry_id: str) -> None:
    assert await hass.config_entries.async_reload(entry_id)
    await hass.async_block_till_done()


async def test_correction_entity(
    hass: HomeAssistant, outdoor_sensor: str, room_sensor: str
) -> None:
    """Scenario: SCN-TGT-005"""
    entry = await setup_house(hass, HOUSE_WITH_LOAD, [LIVING_ROOM])
    await call(hass, "climate", "set_temperature", CLIMATE, temperature=22.0)
    logbook = async_capture_events(hass, "logbook_entry")

    await call(hass, "number", "set_value", CORRECTION, value=-1.0)
    assert any("the plan changed" in e.data["message"] for e in logbook)
    climate = hass.states.get(CLIMATE).attributes
    assert climate["temperature"] == 19.0
    assert climate["target_explained"] == "20 → correction -1 K = 19"
    assert hass.states.get(REASON).state == "setpoint"
    assert hass.states.get(REASON).attributes["correction_k"] == -1.0

    await reload(hass, entry.entry_id)
    assert float(hass.states.get(CORRECTION).state) == -1.0
    assert hass.states.get(CLIMATE).attributes["temperature"] == 19.0

    await call(hass, "select", "select_option", MODE, option="holiday")
    assert float(hass.states.get(TARGET).state) == 16.0
    assert hass.states.get(REASON).attributes["correction_ignored_k"] == -1.0


async def test_holiday_type_set(hass: HomeAssistant, outdoor_sensor: str, room_sensor: str) -> None:
    """Scenario: SCN-HOL-014"""
    entry = await setup_house(hass, HOUSE_WITH_LOAD, [LIVING_ROOM])
    await call(hass, "select", "select_option", HOLIDAY_KIND, option="set")
    await call(hass, "number", "set_value", HOLIDAY_TARGET, value=17.0)
    logbook = async_capture_events(hass, "logbook_entry")

    await call(hass, "select", "select_option", MODE, option="holiday")
    assert float(hass.states.get(TARGET).state) == 17.0
    reason = hass.states.get(REASON).attributes
    assert reason["kind"] == "set"
    assert reason["target_c"] == 17.0
    assert any("all rooms 17 °C" in e.data["message"] for e in logbook)
    assert hass.states.get(SETBACK_ACTIVE).attributes["kind"] == "set"

    await reload(hass, entry.entry_id)
    assert hass.states.get(HOLIDAY_KIND).state == "set"
