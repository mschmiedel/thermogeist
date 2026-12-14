# SPDX-License-Identifier: MIT
"""Estimated radiator output per room (spec MDL-013)."""

import pytest
from freezegun.api import FrozenDateTimeFactory
from homeassistant.config_entries import SOURCE_RECONFIGURE
from homeassistant.core import HomeAssistant

from .test_control import VALVE, controlled_bosch, tick
from .test_thermostats import suggested, thermostat_ids

OUTPUT = "sensor.living_room_estimated_radiator_output"


async def test_estimated_output_from_reported_valve(
    hass: HomeAssistant, outdoor_sensor: str, room_sensor: str, freezer: FrozenDateTimeFactory
) -> None:
    """Scenario: SCN-ROOMS-013"""
    await controlled_bosch(hass)
    hass.states.async_set(VALVE, "39", {"unit_of_measurement": "%"})
    await tick(hass, freezer, 61)

    state = hass.states.get(OUTPUT)
    assert float(state.state) == pytest.approx(173, abs=1)
    assert state.attributes["max_output_w"] == pytest.approx(186, abs=1)
    assert state.attributes["radiators"]["Bath TRV"]["valve_pct"] == 39
    assert state.attributes["radiators"]["Bath TRV"]["valve_source"] == "reported"
    assert "missing" not in state.attributes

    hass.states.async_set(VALVE, "unavailable")
    await tick(hass, freezer, 61)
    state = hass.states.get(OUTPUT)
    assert state.state == "unknown"
    assert state.attributes["missing"] == ["valve_position"]


async def test_house_shows_demand_and_supply_of_rooms(
    hass: HomeAssistant, outdoor_sensor: str, room_sensor: str, freezer: FrozenDateTimeFactory
) -> None:
    """Scenario: SCN-HOUSE-009"""
    await controlled_bosch(hass)
    hass.states.async_set(VALVE, "39", {"unit_of_measurement": "%"})
    await tick(hass, freezer, 61)

    demand = hass.states.get("sensor.home_heat_demand_of_rooms")
    radiators = hass.states.get("sensor.home_estimated_radiator_output_of_rooms")
    devices = hass.states.get("sensor.home_heat_from_devices_of_rooms")
    assert float(demand.state) == pytest.approx(
        float(hass.states.get("sensor.living_room_heat_demand").state), abs=1
    )
    assert float(radiators.state) == pytest.approx(float(hass.states.get(OUTPUT).state), abs=1)
    assert float(devices.state) == 0
    assert radiators.attributes["rooms"] == 1
    assert radiators.attributes["rooms_without_estimate"] == []


async def test_opening_point_from_the_dialog(
    hass: HomeAssistant, outdoor_sensor: str, room_sensor: str, freezer: FrozenDateTimeFactory
) -> None:
    """Scenario: SCN-HEAT-014"""
    entry, _ = await controlled_bosch(hass)
    room_id = next(iter(entry.subentries))
    hass.states.async_set(VALVE, "10", {"unit_of_measurement": "%"})
    await tick(hass, freezer, 61)
    state = hass.states.get(OUTPUT)
    assert float(state.state) == 0
    radiator = state.attributes["radiators"]["Bath TRV"]
    assert radiator["opening_point_pct"] == 10
    assert radiator["opening_point_source"] == "default"
    runtime = entry.runtime_data
    learning_key = runtime.learning_key(room_id)
    hardware_key = runtime._hardware_key(room_id)

    (thermostat_id,) = thermostat_ids(entry)
    result = await hass.config_entries.subentries.async_init(
        (entry.entry_id, "room"), context={"source": SOURCE_RECONFIGURE, "subentry_id": room_id}
    )
    result = await hass.config_entries.subentries.async_configure(
        result["flow_id"], {"next_step_id": "edit_thermostat"}
    )
    result = await hass.config_entries.subentries.async_configure(
        result["flow_id"], {"thermostat": thermostat_id}
    )
    device = runtime.thermostats[thermostat_id].device_id
    result = await hass.config_entries.subentries.async_configure(
        result["flow_id"], {"device": device, "rated_output": 700.0, "opening_point": 7.0}
    )
    result = await hass.config_entries.subentries.async_configure(
        result["flow_id"], suggested(result)
    )
    await hass.async_block_till_done()
    assert result["reason"] == "reconfigure_successful"
    await tick(hass, freezer, 61)

    state = hass.states.get(OUTPUT)
    assert float(state.state) > 0
    radiator = state.attributes["radiators"]["Bath TRV"]
    assert radiator["opening_point_pct"] == 7
    assert radiator["opening_point_source"] == "entered"
    runtime = entry.runtime_data
    assert runtime.learning_key(room_id) != learning_key
    assert runtime._hardware_key(room_id) == hardware_key
