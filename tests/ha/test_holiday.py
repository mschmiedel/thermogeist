# SPDX-License-Identifier: MIT
"""Holiday mode in Home Assistant (spec RUL-050 to RUL-057)."""

from datetime import timedelta
from typing import Any

from freezegun.api import FrozenDateTimeFactory
from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.common import async_capture_events

from custom_components.thermogeist.core.house import CentralMode

from .conftest import HOUSE_WITH_LOAD, LIVING_ROOM, report_room_temperature, setup_house
from .test_control import DEVICE_CLIMATE, Calls, controlled_bosch, switch, tick

MODE = "select.home_central_mode"
UNTIL = "datetime.home_holiday_until"
HEATING_UP_FROM = "sensor.home_heating_up_from"
NO_END = "button.home_holiday_no_end_date"
SETBACK_ACTIVE = "binary_sensor.home_holiday_setback_active"
REASON = "sensor.living_room_active_reason"
TARGET = "sensor.living_room_target_temperature"
CLIMATE = "climate.living_room"
HOLIDAY_LENGTH = timedelta(days=3)
HEAT_UP = timedelta(hours=24)
ROOM_C = 19.5


async def central(hass: HomeAssistant, option: str) -> None:
    await hass.services.async_call(
        "select", "select_option", {"entity_id": MODE, "option": option}, blocking=True
    )


def central_directly(entry: Any, option: str) -> None:
    """The Bosch test setup mocks the select service; set the mode on the runtime instead."""
    entry.runtime_data.set_central_mode(CentralMode(option))


async def advance(hass: HomeAssistant, freezer: FrozenDateTimeFactory, delta: timedelta) -> None:
    """Move time in hours; the room sensor keeps reporting, as a real one does."""
    left = delta
    while left > timedelta(0):
        step = min(left, timedelta(hours=1))
        left -= step
        await tick(hass, freezer, step.total_seconds())
        report_room_temperature(hass, ROOM_C)
        await hass.async_block_till_done()


async def set_until(hass: HomeAssistant, delta: timedelta) -> None:
    until = (dt_util.utcnow() + delta).replace(microsecond=0)
    await hass.services.async_call(
        "datetime", "set_value", {"entity_id": UNTIL, "datetime": until}, blocking=True
    )


def value(hass: HomeAssistant, entity_id: str) -> str:
    return hass.states.get(entity_id).state


async def test_holiday_reaches_rooms_and_thermostats(
    hass: HomeAssistant, outdoor_sensor: str, room_sensor: str, freezer: FrozenDateTimeFactory
) -> None:
    """Scenario: SCN-HOL-006"""
    entry, calls = await controlled_bosch(hass)
    await switch(hass, True)
    await tick(hass, freezer, 91)

    central_directly(entry, "holiday")
    await tick(hass, freezer, 60)

    assert value(hass, REASON) == "holiday"
    assert float(value(hass, TARGET)) == 16.0
    climate = hass.states.get(CLIMATE)
    assert climate.attributes["temperature"] == 16.0
    assert climate.attributes["base_setpoint"] == 20.0
    assert climate.attributes["effective_target"] == 16.0
    assert climate.attributes["active_reason"] == "holiday"
    assert Calls.values(calls.climate, DEVICE_CLIMATE, "temperature")[-1] == 16.0


async def test_heating_up_and_end(
    hass: HomeAssistant, outdoor_sensor: str, room_sensor: str, freezer: FrozenDateTimeFactory
) -> None:
    """Scenario: SCN-HOL-007"""
    await setup_house(hass, HOUSE_WITH_LOAD, [LIVING_ROOM])
    logbook = async_capture_events(hass, "logbook_entry")
    await set_until(hass, HOLIDAY_LENGTH)
    await central(hass, "holiday")
    until = dt_util.parse_datetime(value(hass, UNTIL))
    assert dt_util.parse_datetime(value(hass, HEATING_UP_FROM)) == until - HEAT_UP

    await advance(hass, freezer, HOLIDAY_LENGTH - HEAT_UP - timedelta(minutes=1))
    assert value(hass, REASON) == "holiday"
    await advance(hass, freezer, timedelta(minutes=2))
    assert value(hass, REASON) == "holiday_preheat"
    assert float(value(hass, TARGET)) == 20.0
    assert any("heating up" in e.data["message"] for e in logbook)

    await advance(hass, freezer, HEAT_UP)
    assert value(hass, MODE) == "auto"
    assert value(hass, REASON) == "setpoint"
    assert value(hass, UNTIL) == "unknown"
    assert value(hass, HEATING_UP_FROM) == "unknown"
    assert any("holiday over" in e.data["message"] for e in logbook)


async def test_thermostat_turned_during_holiday(
    hass: HomeAssistant, outdoor_sensor: str, room_sensor: str, freezer: FrozenDateTimeFactory
) -> None:
    """Scenario: SCN-HOL-008"""
    entry, _calls = await controlled_bosch(hass)
    await switch(hass, True)
    await tick(hass, freezer, 91)
    central_directly(entry, "holiday")
    await tick(hass, freezer, 60)
    logbook = async_capture_events(hass, "logbook_entry")

    hass.states.async_set(DEVICE_CLIMATE, "heat", {"temperature": 19.0})
    await tick(hass, freezer, 21)

    assert float(value(hass, TARGET)) == 19.0
    assert value(hass, REASON) == "manual_override"
    assert hass.states.get(REASON).attributes["value"] == 19.0
    climate = hass.states.get(CLIMATE).attributes
    assert climate["temperature"] == 19.0
    assert climate["base_setpoint"] == 20.0
    assert climate["override"] == 19.0
    assert any("until the next change" in e.data["message"] for e in logbook)

    hass.states.async_set(DEVICE_CLIMATE, "heat", {"temperature": 10.0})
    await tick(hass, freezer, 21)
    assert float(value(hass, TARGET)) == 10.0

    central_directly(entry, "auto")
    await hass.async_block_till_done()
    assert float(value(hass, TARGET)) == 20.0
    assert hass.states.get(CLIMATE).attributes["override"] is None
    assert any("the plan changed" in e.data["message"] for e in logbook)
    central_directly(entry, "holiday")
    await hass.async_block_till_done()
    assert float(value(hass, TARGET)) == 16.0


async def test_holiday_ends_after_a_restart_past_its_end(
    hass: HomeAssistant, outdoor_sensor: str, room_sensor: str, freezer: FrozenDateTimeFactory
) -> None:
    """Scenario: SCN-HOL-009"""
    entry = await setup_house(hass, HOUSE_WITH_LOAD, [LIVING_ROOM])
    await set_until(hass, HOLIDAY_LENGTH)
    await central(hass, "holiday")
    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()

    freezer.tick(HOLIDAY_LENGTH - HEAT_UP / 2)
    report_room_temperature(hass, ROOM_C)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert value(hass, MODE) == "holiday"
    assert value(hass, REASON) == "holiday_preheat"

    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()
    freezer.tick(HEAT_UP)
    report_room_temperature(hass, ROOM_C)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert value(hass, MODE) == "auto"
    assert value(hass, REASON) == "setpoint"


async def test_end_in_the_past_means_no_end(
    hass: HomeAssistant, outdoor_sensor: str, room_sensor: str, freezer: FrozenDateTimeFactory
) -> None:
    """Scenario: SCN-HOL-010"""
    await setup_house(hass, HOUSE_WITH_LOAD, [LIVING_ROOM])
    await set_until(hass, timedelta(hours=1))
    await tick(hass, freezer, timedelta(hours=2).total_seconds())

    await central(hass, "holiday")
    assert value(hass, UNTIL) == "unknown"
    await advance(hass, freezer, timedelta(days=30))
    assert value(hass, MODE) == "holiday"
    assert value(hass, REASON) == "holiday"

    await set_until(hass, HOLIDAY_LENGTH)
    assert value(hass, UNTIL) != "unknown"
    await hass.services.async_call("button", "press", {"entity_id": NO_END}, blocking=True)
    assert value(hass, UNTIL) == "unknown"
    assert value(hass, HEATING_UP_FROM) == "unknown"


async def test_signal_for_the_heat_generator(
    hass: HomeAssistant, outdoor_sensor: str, room_sensor: str, freezer: FrozenDateTimeFactory
) -> None:
    """Scenario: SCN-HOL-011"""
    await setup_house(hass, HOUSE_WITH_LOAD, [LIVING_ROOM])
    assert value(hass, SETBACK_ACTIVE) == "off"

    await set_until(hass, HOLIDAY_LENGTH)
    await central(hass, "holiday")
    signal = hass.states.get(SETBACK_ACTIVE)
    assert signal.state == "on"
    assert signal.attributes["setback_k"] == 4.0
    until = dt_util.parse_datetime(signal.attributes["until"])
    assert dt_util.parse_datetime(signal.attributes["preheat_from"]) == until - HEAT_UP

    await advance(hass, freezer, HOLIDAY_LENGTH - HEAT_UP - timedelta(minutes=1))
    assert value(hass, SETBACK_ACTIVE) == "on"
    await advance(hass, freezer, timedelta(minutes=2))
    assert value(hass, SETBACK_ACTIVE) == "off"
    assert value(hass, MODE) == "holiday"

    await hass.services.async_call("button", "press", {"entity_id": NO_END}, blocking=True)
    assert value(hass, SETBACK_ACTIVE) == "on"  # no end: no heating up in advance
    await central(hass, "auto")
    assert value(hass, SETBACK_ACTIVE) == "off"


async def test_logbook_says_what_the_holiday_does(
    hass: HomeAssistant, outdoor_sensor: str, room_sensor: str, freezer: FrozenDateTimeFactory
) -> None:
    """Scenario: SCN-HOL-012"""
    await setup_house(hass, HOUSE_WITH_LOAD, [LIVING_ROOM])
    logbook = async_capture_events(hass, "logbook_entry")

    await central(hass, "holiday")
    await hass.async_block_till_done()
    started = [e.data["message"] for e in logbook]
    assert started == [
        "holiday without an end date: rooms 4 K lower, not below 15 °C, "
        "until the central mode is changed"
    ]

    await central(hass, "auto")
    await set_until(hass, HOLIDAY_LENGTH)
    until = dt_util.parse_datetime(value(hass, UNTIL))
    logbook.clear()
    await central(hass, "holiday")
    await hass.async_block_till_done()
    local = dt_util.as_local
    assert [e.data["message"] for e in logbook] == [
        f"holiday until {local(until):%Y-%m-%d %H:%M}: rooms 4 K lower, not below 15 °C; "
        f"heating up from {local(until - HEAT_UP):%Y-%m-%d %H:%M}"
    ]


async def test_rooms_show_the_target_chain(
    hass: HomeAssistant, outdoor_sensor: str, room_sensor: str
) -> None:
    """Scenario: SCN-TGT-003"""
    await setup_house(hass, HOUSE_WITH_LOAD, [LIVING_ROOM])
    assert hass.states.get(CLIMATE).attributes["target_explained"] == "20"

    await central(hass, "holiday")
    explained = "20 → holiday -4 K = 16 → floor ≥ 15 = 16 → own_setpoint ≤ 20 = 16"
    climate = hass.states.get(CLIMATE).attributes
    reason = hass.states.get(REASON).attributes
    assert climate["target_explained"] == explained
    assert reason["target_explained"] == explained
    assert [s["changed"] for s in climate["target_chain"]] == [True, False, False]
    assert climate["target_chain"][0] == {
        "source": "holiday",
        "kind": "shift",
        "value": -4.0,
        "result": 16.0,
        "changed": True,
    }

    await central(hass, "stop")
    assert value(hass, REASON) == "central_stop"
    assert hass.states.get(CLIMATE).attributes["target_explained"] == "20"
