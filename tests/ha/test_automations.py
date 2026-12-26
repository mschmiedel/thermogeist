# SPDX-License-Identifier: MIT
"""Automations change the base setpoint, people override (spec OVR-013)."""

from homeassistant.core import Context, HomeAssistant
from homeassistant.setup import async_setup_component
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


def room(hass: HomeAssistant) -> tuple[str, float, float]:
    """Active reason, what applies now, and the base setpoint."""
    climate = hass.states.get(CLIMATE).attributes
    return hass.states.get(REASON).state, climate["temperature"], climate["base_setpoint"]


async def test_automation_changes_the_base(
    hass: HomeAssistant, outdoor_sensor: str, room_sensor: str
) -> None:
    """Scenario: SCN-OVR-006"""
    await setup_house(hass, HOUSE_WITH_LOAD, [LIVING_ROOM])
    assert await async_setup_component(
        hass, "script", {"script": {"warm": {"sequence": [set_climate(22.0)]}}}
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
    logbook = async_capture_events(hass, "logbook_entry")

    await fire(hass, "hourly")
    await fire(hass, "hourly")
    assert room(hass) == ("setpoint", 21.0, 21.0)
    assert [e.data["message"] for e in logbook] == [
        'base setpoint changed from 20.0 to 21.0 °C by the automation "Weather"'
    ]

    await hass.services.async_call(
        "select", "select_option", {"entity_id": MODE, "option": "holiday"}, blocking=True
    )
    await hass.async_block_till_done()
    await fire(hass, "hourly")
    assert room(hass) == ("holiday", 17.0, 21.0)
    await fire(hass, "scripted")
    assert room(hass) == ("holiday", 18.0, 22.0)
    assert any("Via script" in e.data["message"] for e in logbook)

    await hass.services.async_call(
        "climate",
        "set_temperature",
        {"entity_id": CLIMATE, "temperature": 19.0},
        blocking=True,
        context=Context(),
    )
    await hass.async_block_till_done()
    assert room(hass) == ("manual_override", 19.0, 22.0)
    await fire(hass, "scripted")
    assert room(hass) == ("manual_override", 19.0, 22.0)
    await fire(hass, "hourly")
    assert room(hass) == ("holiday", 17.0, 21.0)
