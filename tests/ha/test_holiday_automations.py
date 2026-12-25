# SPDX-License-Identifier: MIT
"""Automations and the holiday target (spec RUL-063)."""

from datetime import timedelta

from homeassistant.core import Context, HomeAssistant
from homeassistant.setup import async_setup_component
from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.common import async_capture_events

from .conftest import HOUSE_WITH_LOAD, LIVING_ROOM, setup_house

CLIMATE = "climate.living_room"
REASON = "sensor.living_room_active_reason"
MODE = "select.home_central_mode"


def set_climate(value: float) -> dict[str, object]:
    return {
        "action": "climate.set_temperature",
        "target": {"entity_id": CLIMATE},
        "data": {"temperature": value},
    }


async def fire(hass: HomeAssistant, event: str) -> None:
    hass.bus.async_fire(event)
    await hass.async_block_till_done()


def room(hass: HomeAssistant) -> tuple[str, float]:
    return hass.states.get(REASON).state, hass.states.get(CLIMATE).attributes["temperature"]


async def test_automation_ignored_during_holiday(
    hass: HomeAssistant, outdoor_sensor: str, room_sensor: str
) -> None:
    """Scenario: SCN-HOL-015"""
    await setup_house(hass, HOUSE_WITH_LOAD, [LIVING_ROOM])
    assert await async_setup_component(
        hass, "script", {"script": {"warm": {"sequence": [set_climate(21.0)]}}}
    )
    assert await async_setup_component(
        hass,
        "automation",
        {
            "automation": [
                {
                    "alias": "Weather",
                    "triggers": {"trigger": "event", "event_type": "hourly"},
                    "actions": [set_climate(21.0)],
                },
                {
                    "alias": "Via script",
                    "triggers": {"trigger": "event", "event_type": "scripted"},
                    "actions": [{"action": "script.warm"}],
                },
            ]
        },
    )
    await hass.async_block_till_done()

    await fire(hass, "hourly")
    assert room(hass) == ("manual_override", 21.0)

    await hass.services.async_call(
        "select", "select_option", {"entity_id": MODE, "option": "holiday"}, blocking=True
    )
    await hass.async_block_till_done()
    assert room(hass) == ("holiday", 16.0)

    logbook = async_capture_events(hass, "logbook_entry")
    await fire(hass, "hourly")
    await fire(hass, "hourly")
    assert room(hass) == ("holiday", 16.0)
    await fire(hass, "scripted")
    assert room(hass) == ("holiday", 16.0)
    ignored = [e.data["message"] for e in logbook if "ignored" in e.data["message"]]
    assert len(ignored) == 2
    assert "Weather" in ignored[0]
    assert "Via script" in ignored[1]

    await hass.services.async_call(
        "climate",
        "set_temperature",
        {"entity_id": CLIMATE, "temperature": 19.0},
        blocking=True,
        context=Context(),
    )
    await hass.async_block_till_done()
    assert room(hass) == ("manual_override", 19.0)
    await fire(hass, "hourly")
    assert room(hass) == ("manual_override", 19.0)

    await hass.services.async_call(
        "datetime",
        "set_value",
        {
            "entity_id": "datetime.home_holiday_until",
            "datetime": dt_util.utcnow() + timedelta(hours=2),
        },
        blocking=True,
    )
    await hass.async_block_till_done()
    assert room(hass) == ("holiday_preheat", 20.0)
    await fire(hass, "hourly")
    assert room(hass) == ("manual_override", 21.0)
