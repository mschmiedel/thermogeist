# SPDX-License-Identifier: MIT
"""Control mode against a simulated Bosch BTH-RA (spec ACT-040 to ACT-045, OVR-001, RUL-010)."""

from datetime import timedelta
from itertools import pairwise
from typing import Any

import pytest
from freezegun.api import FrozenDateTimeFactory
from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.helpers import issue_registry as ir
from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.common import (
    async_capture_events,
    async_fire_time_changed,
    async_mock_service,
)

from custom_components.thermogeist.const import DOMAIN
from custom_components.thermogeist.core.profiles import ControlSetting

from .conftest import HOUSE_WITH_LOAD, LIVING_ROOM, report_room_temperature, setup_house
from .test_thermostats import (
    FLOW_SENSOR,
    assign,
    sonoff,
    start_thermostat,
    suggested,
    thermostat_ids,
    z2m_device,
)
from .test_thermostats import (
    PLANNED as PLANNED_VALVE,
)

SWITCH = "switch.living_room_control"
REASON = "sensor.living_room_active_reason"
VALVE = "number.bath_trv_pi_heating_demand"
REMOTE = "number.bath_trv_remote_temperature"
MODE = "select.bath_trv_operating_mode"
DEVICE_CLIMATE = "climate.bath_trv_climate"
WINDOW = "binary_sensor.living_room_window"


class Calls:
    def __init__(self, hass: HomeAssistant) -> None:
        self.number = async_mock_service(hass, "number", "set_value")
        self.select = async_mock_service(hass, "select", "select_option")
        self.climate = async_mock_service(hass, "climate", "set_temperature")

    @staticmethod
    def values(calls: list[ServiceCall], entity_id: str, key: str) -> list[Any]:
        return [c.data[key] for c in calls if c.data["entity_id"] == entity_id]


async def controlled_bosch(hass: HomeAssistant, windows: bool = False) -> tuple[Any, Calls]:
    hass.states.async_set(FLOW_SENSOR, "40.0", {"device_class": "temperature"})
    room = {**LIVING_ROOM, "window_sensors": [WINDOW]} if windows else LIVING_ROOM
    if windows:
        hass.states.async_set(WINDOW, "off", {"device_class": "window"})
    entry = await setup_house(
        hass, {**HOUSE_WITH_LOAD, "flow_temperature_entity": FLOW_SENSOR}, [room]
    )
    room_id = next(iter(entry.subentries))
    device_id = z2m_device(
        hass,
        "Bath TRV",
        "Bosch",
        "BTH-RA",
        {
            "climate": ("climate", "heat"),
            "pi_heating_demand": ("number", "39", "%"),
            "remote_temperature": ("number", "20", "°C"),
            "operating_mode": ("select", "schedule"),
        },
    )
    hass.states.async_set(DEVICE_CLIMATE, "heat", {"temperature": 20.0})
    await assign(hass, entry.entry_id, room_id, device_id, 700.0)
    calls = Calls(hass)
    return entry, calls


async def tick(hass: HomeAssistant, freezer: FrozenDateTimeFactory, seconds: float) -> None:
    freezer.tick(timedelta(seconds=seconds))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()


async def switch(hass: HomeAssistant, on: bool) -> None:
    await hass.services.async_call(
        "switch", "turn_on" if on else "turn_off", {"entity_id": SWITCH}, blocking=True
    )


async def test_observe_mode_writes_nothing(
    hass: HomeAssistant, outdoor_sensor: str, room_sensor: str, freezer: FrozenDateTimeFactory
) -> None:
    """Scenario: SCN-CONTROL-001"""
    _, calls = await controlled_bosch(hass)

    await tick(hass, freezer, 180)

    assert hass.states.get(SWITCH).state == "off"
    assert calls.number == calls.select == calls.climate == []


async def test_control_writes_after_startup_hold(
    hass: HomeAssistant, outdoor_sensor: str, room_sensor: str, freezer: FrozenDateTimeFactory
) -> None:
    """Scenario: SCN-CONTROL-002"""
    _, calls = await controlled_bosch(hass)

    await switch(hass, True)
    assert hass.states.get(REASON).state == "startup_hold"
    assert calls.number == []

    await tick(hass, freezer, 91)

    assert hass.states.get(REASON).state == "setpoint"
    assert Calls.values(calls.select, MODE, "option") == ["manual"]
    planned_state = hass.states.get("sensor.living_room_planned_valve_position")
    assert planned_state.attributes["mode"] == "control"
    planned = float(planned_state.state)
    assert Calls.values(calls.number, VALVE, "value") == [planned]
    assert Calls.values(calls.number, REMOTE, "value") == [19.5]
    assert calls.climate == []  # device already shows 20 °C


async def test_switching_off_restores_the_device(
    hass: HomeAssistant, outdoor_sensor: str, room_sensor: str, freezer: FrozenDateTimeFactory
) -> None:
    """Scenario: SCN-CONTROL-003"""
    _, calls = await controlled_bosch(hass)
    await switch(hass, True)
    await tick(hass, freezer, 91)

    await switch(hass, False)

    assert Calls.values(calls.select, MODE, "option") == ["manual", "schedule"]
    assert Calls.values(calls.number, VALVE, "value")[-1] == 39.0


async def test_gives_up_when_device_keeps_regulating(
    hass: HomeAssistant, outdoor_sensor: str, room_sensor: str, freezer: FrozenDateTimeFactory
) -> None:
    """Scenario: SCN-CONTROL-004"""
    entry, calls = await controlled_bosch(hass)
    await switch(hass, True)
    await tick(hass, freezer, 91)
    hass.states.async_set(VALVE, "14", {"unit_of_measurement": "%"})
    logbook = async_capture_events(hass, "logbook_entry")

    for _ in range(40):
        await tick(hass, freezer, 60)

    written = Calls.values(calls.number, VALVE, "value")
    assert len(written) >= 4
    assert written[:4] == [written[0]] * 4  # first write + three rewrites of the same value
    assert hass.states.get(SWITCH).state == "off"
    (thermostat_id,) = thermostat_ids(entry)
    issue = ir.async_get(hass).async_get_issue(
        "thermogeist", f"device_overrides_valve_{thermostat_id}"
    )
    assert issue is not None
    assert any("Bath TRV" in e.data["message"] for e in logbook)


async def test_setpoint_on_device_becomes_room_setpoint(
    hass: HomeAssistant, outdoor_sensor: str, room_sensor: str, freezer: FrozenDateTimeFactory
) -> None:
    """Scenario: SCN-CONTROL-005"""
    await controlled_bosch(hass)
    await switch(hass, True)
    await tick(hass, freezer, 91)
    logbook = async_capture_events(hass, "logbook_entry")

    hass.states.async_set(DEVICE_CLIMATE, "heat", {"temperature": 22.0})
    await tick(hass, freezer, 10)
    assert hass.states.get("climate.living_room").attributes["temperature"] == 20.0
    await tick(hass, freezer, 11)

    assert hass.states.get("climate.living_room").attributes["temperature"] == 22.0
    assert any("22.0" in e.data["message"] for e in logbook)


async def test_window_closes_valve_and_reopens(
    hass: HomeAssistant, outdoor_sensor: str, room_sensor: str, freezer: FrozenDateTimeFactory
) -> None:
    """Scenario: SCN-CONTROL-006"""
    _, calls = await controlled_bosch(hass, windows=True)
    await switch(hass, True)
    await tick(hass, freezer, 91)
    before = Calls.values(calls.number, VALVE, "value")[-1]

    hass.states.async_set(WINDOW, "on", {"device_class": "window"})
    await tick(hass, freezer, 31)
    assert hass.states.get(REASON).state == "window_open"
    assert Calls.values(calls.number, VALVE, "value")[-1] == 0.0

    hass.states.async_set(WINDOW, "off", {"device_class": "window"})
    await tick(hass, freezer, 5)
    assert hass.states.get(REASON).state == "window_open"  # resume delay 10 s
    await tick(hass, freezer, 6)
    assert hass.states.get(REASON).state == "setpoint"
    assert Calls.values(calls.number, VALVE, "value")[-1] == pytest.approx(before, abs=1)


OLD_CLIMATE = "climate.old_trv_climate"


async def controlled_old_trv(hass: HomeAssistant, windows: bool = False) -> Calls:
    """A thermostat without valve access and without external input."""
    room = {**LIVING_ROOM, "window_sensors": [WINDOW]} if windows else LIVING_ROOM
    if windows:
        hass.states.async_set(WINDOW, "off", {"device_class": "window"})
    entry = await setup_house(hass, HOUSE_WITH_LOAD, [room])
    room_id = next(iter(entry.subentries))
    device_id = z2m_device(hass, "Old TRV", "Acme", "X1", {"climate": ("climate", "heat")})
    hass.states.async_set(OLD_CLIMATE, "heat", {"temperature": 20.0, "current_temperature": 22.0})
    await assign(hass, entry.entry_id, room_id, device_id, None)
    return Calls(hass)


async def test_setpoint_thermostat_aims_at_the_room_temperature(
    hass: HomeAssistant, outdoor_sensor: str, room_sensor: str, freezer: FrozenDateTimeFactory
) -> None:
    """Scenario: SCN-CONTROL-010"""
    calls = await controlled_old_trv(hass)

    await switch(hass, True)
    await tick(hass, freezer, 91)

    # Device reads 22.0, room 19.5: +2.5 K offset on the 20 °C target.
    assert Calls.values(calls.climate, OLD_CLIMATE, "temperature") == [22.5]
    assert calls.number == []
    kind = hass.states.get("sensor.living_room_kind_old_trv").attributes
    assert kind["strategy"] == "automatic"
    assert kind["last_write_value"] == 22.5
    assert kind["setpoint_offset"] == 2.5

    await switch(hass, False)
    assert Calls.values(calls.climate, OLD_CLIMATE, "temperature")[-1] == 20.0


async def test_setpoint_thermostat_window_and_knob(
    hass: HomeAssistant, outdoor_sensor: str, room_sensor: str, freezer: FrozenDateTimeFactory
) -> None:
    """Scenario: SCN-CONTROL-011"""
    calls = await controlled_old_trv(hass, windows=True)
    await switch(hass, True)
    await tick(hass, freezer, 91)
    hass.states.async_set(OLD_CLIMATE, "heat", {"temperature": 22.5, "current_temperature": 22.0})

    hass.states.async_set(WINDOW, "on", {"device_class": "window"})
    await tick(hass, freezer, 31)
    assert Calls.values(calls.climate, OLD_CLIMATE, "temperature")[-1] == 5.0
    hass.states.async_set(WINDOW, "off", {"device_class": "window"})
    await tick(hass, freezer, 11)
    assert Calls.values(calls.climate, OLD_CLIMATE, "temperature")[-1] == 22.5
    hass.states.async_set(OLD_CLIMATE, "heat", {"temperature": 22.5, "current_temperature": 22.0})
    await tick(hass, freezer, 120)  # past the window grace period (OVR-005)

    # OVR-004: the knob of a setpoint thermostat is ignored and its value replaced.
    written = len(calls.climate)
    hass.states.async_set(OLD_CLIMATE, "heat", {"temperature": 23.5, "current_temperature": 22.0})
    await tick(hass, freezer, 61)
    assert hass.states.get("climate.living_room").attributes["temperature"] == 20.0
    assert Calls.values(calls.climate[written:], OLD_CLIMATE, "temperature") == [22.5]


async def test_device_window_function_is_not_adopted(
    hass: HomeAssistant, outdoor_sensor: str, room_sensor: str, freezer: FrozenDateTimeFactory
) -> None:
    """Scenario: SCN-CONTROL-014"""
    _, calls = await controlled_bosch(hass, windows=True)
    await switch(hass, True)
    await tick(hass, freezer, 91)
    logbook = async_capture_events(hass, "logbook_entry")

    hass.states.async_set(WINDOW, "on", {"device_class": "window"})
    await tick(hass, freezer, 31)
    assert Calls.values(calls.climate, DEVICE_CLIMATE, "temperature")[-1] == 7.0
    hass.states.async_set(DEVICE_CLIMATE, "heat", {"temperature": 8.0})
    await tick(hass, freezer, 21)
    assert hass.states.get("climate.living_room").attributes["temperature"] == 20.0

    hass.states.async_set(WINDOW, "off", {"device_class": "window"})
    await tick(hass, freezer, 11)
    hass.states.async_set(DEVICE_CLIMATE, "heat", {"temperature": 8.0})
    for _ in range(18):
        await tick(hass, freezer, 10)

    assert hass.states.get("climate.living_room").attributes["temperature"] == 20.0
    assert Calls.values(calls.climate, DEVICE_CLIMATE, "temperature")[-1] == 20.0
    assert not any("manual" in str(e.data) or "8.0" in e.data["message"] for e in logbook)


async def test_bosch_can_be_controlled_by_setpoint(
    hass: HomeAssistant, outdoor_sensor: str, room_sensor: str, freezer: FrozenDateTimeFactory
) -> None:
    """Scenario: SCN-CONTROL-012"""
    hass.states.async_set(FLOW_SENSOR, "40.0", {"device_class": "temperature"})
    entry = await setup_house(
        hass, {**HOUSE_WITH_LOAD, "flow_temperature_entity": FLOW_SENSOR}, [LIVING_ROOM]
    )
    room_id = next(iter(entry.subentries))
    device_id = z2m_device(
        hass,
        "Bath TRV",
        "Bosch",
        "BTH-RA",
        {
            "climate": ("climate", "heat"),
            "pi_heating_demand": ("number", "39", "%"),
            "remote_temperature": ("number", "20", "°C"),
            "operating_mode": ("select", "schedule"),
        },
    )
    hass.states.async_set(DEVICE_CLIMATE, "heat", {"temperature": 18.0})
    await assign(hass, entry.entry_id, room_id, device_id, 700.0, strategy="setpoint")
    calls = Calls(hass)

    await switch(hass, True)
    await tick(hass, freezer, 91)

    assert hass.states.get("sensor.living_room_kind_bath_trv").state == "setpoint"
    assert Calls.values(calls.number, VALVE, "value") == []
    assert Calls.values(calls.number, REMOTE, "value") == [19.5]
    assert Calls.values(calls.select, MODE, "option") == ["manual"]
    assert Calls.values(calls.climate, DEVICE_CLIMATE, "temperature") == [20.0]


async def test_bosch_valve_is_confirmed_before_it_times_out(
    hass: HomeAssistant, outdoor_sensor: str, room_sensor: str, freezer: FrozenDateTimeFactory
) -> None:
    """Scenario: SCN-CONTROL-008"""
    _, calls = await controlled_bosch(hass)
    await switch(hass, True)
    await tick(hass, freezer, 91)
    last_write = dt_util.utcnow()
    seen = len(Calls.values(calls.number, VALVE, "value"))

    for _ in range(60):
        report_room_temperature(hass, 19.5)
        await tick(hass, freezer, 60)
        written = Calls.values(calls.number, VALVE, "value")
        if len(written) > seen:
            seen, last_write = len(written), dt_util.utcnow()
            hass.states.async_set(VALVE, str(written[-1]), {"unit_of_measurement": "%"})
        elif dt_util.utcnow() - last_write >= timedelta(minutes=15):
            # Like the real Bosch: an external valve position is dropped after 15 minutes.
            hass.states.async_set(VALVE, "0", {"unit_of_measurement": "%"})

    written = Calls.values(calls.number, VALVE, "value")
    assert len(written) >= 6  # first write + confirmations every 10 minutes
    assert hass.states.get(VALVE).state != "0"
    assert hass.states.get(SWITCH).state == "on"
    assert not ir.async_get(hass).issues


async def test_plan_is_not_recomputed_on_sensor_noise(
    hass: HomeAssistant, outdoor_sensor: str, room_sensor: str, freezer: FrozenDateTimeFactory
) -> None:
    """Scenario: SCN-THERMO-010"""
    await controlled_bosch(hass)
    changes = async_capture_events(hass, "state_changed")

    for i in range(10):
        hass.states.async_set(
            FLOW_SENSOR, "40.0" if i % 2 else "40.25", {"device_class": "temperature"}
        )
        await tick(hass, freezer, 5)

    planned = [
        e for e in changes if e.data["entity_id"] == "sensor.living_room_planned_valve_position"
    ]
    assert len(planned) <= 1


async def test_confirmation_interval_is_configurable(
    hass: HomeAssistant, outdoor_sensor: str, room_sensor: str, freezer: FrozenDateTimeFactory
) -> None:
    """Scenario: SCN-CONTROL-009"""
    hass.states.async_set(FLOW_SENSOR, "40.0", {"device_class": "temperature"})
    entry = await setup_house(
        hass, {**HOUSE_WITH_LOAD, "flow_temperature_entity": FLOW_SENSOR}, [LIVING_ROOM]
    )
    room_id = next(iter(entry.subentries))
    device_id = z2m_device(
        hass,
        "Bath TRV",
        "Bosch",
        "BTH-RA",
        {"climate": ("climate", "heat"), "pi_heating_demand": ("number", "39", "%")},
    )
    hass.states.async_set(DEVICE_CLIMATE, "heat", {"temperature": 20.0})
    result = await start_thermostat(hass, entry.entry_id, room_id, device_id)
    roles = suggested(result)
    assert roles.pop("valve_refresh_minutes") == 10.0  # from the Bosch profile
    await hass.config_entries.subentries.async_configure(result["flow_id"], roles)  # cleared = off
    await hass.async_block_till_done()
    calls = Calls(hass)
    await switch(hass, True)
    await tick(hass, freezer, 91)

    for _ in range(30):
        report_room_temperature(hass, 19.5)
        await tick(hass, freezer, 60)
        written = Calls.values(calls.number, VALVE, "value")
        if written:
            # The device takes every value it gets.
            hass.states.async_set(VALVE, str(written[-1]), {"unit_of_measurement": "%"})

    written = Calls.values(calls.number, VALVE, "value")
    assert written
    # Without a confirmation interval an unchanged position is never written again.
    assert all(a != b for a, b in pairwise(written))
    kind = hass.states.get("sensor.living_room_kind_bath_trv").attributes
    assert kind["valve_refresh_minutes"] is None
    assert kind["last_write"] is not None
    assert kind["last_confirmation"] is None
    assert kind["rewrites_last_hour"] == 0


async def test_restart_starts_from_the_reported_valve(
    hass: HomeAssistant, outdoor_sensor: str, room_sensor: str
) -> None:
    """Scenario: SCN-THERMO-011"""
    entry, _ = await controlled_bosch(hass)

    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()

    planned = hass.states.get("sensor.living_room_planned_valve_position")
    assert float(planned.state) == pytest.approx(39, abs=1)


async def test_sonoff_rest_position_follows_relaxed_minimum(
    hass: HomeAssistant, outdoor_sensor: str, room_sensor: str, freezer: FrozenDateTimeFactory
) -> None:
    """Scenario: SCN-CONTROL-015"""
    hass.states.async_set(FLOW_SENSOR, "40.0", {"device_class": "temperature"})
    entry = await setup_house(
        hass, {**HOUSE_WITH_LOAD, "flow_temperature_entity": FLOW_SENSOR}, [LIVING_ROOM]
    )
    room_id = next(iter(entry.subentries))
    await assign(hass, entry.entry_id, room_id, sonoff(hass), 2000.0)
    calls = Calls(hass)
    opening = "number.living_trv_valve_opening_degree"
    closing = "number.living_trv_valve_closing_degree"

    async def minutes(count: int, room_c: float) -> None:
        for _ in range(count):
            report_room_temperature(hass, room_c)
            await tick(hass, freezer, 60)
            for entity in (opening, closing):  # the device keeps what it was told
                if written := Calls.values(calls.number, entity, "value"):
                    hass.states.async_set(entity, str(written[-1]), {"unit_of_measurement": "%"})

    await switch(hass, True)
    await minutes(2, 19.5)
    assert Calls.values(calls.number, closing, "value")[-1] == 80.0

    await minutes(8 * 60, 23.0)
    assert "min_opening_relaxed" in hass.states.get(PLANNED_VALVE).attributes["limits"]
    assert Calls.values(calls.number, closing, "value")[-1] > 80.0

    # Below the target the plan climbs back, rate-limited; the closing degree follows it and
    # is at the minimum again once the plan has reached it.
    await minutes(4 * 60, 19.8)
    assert float(hass.states.get(PLANNED_VALVE).state) >= 20.0
    assert Calls.values(calls.number, closing, "value")[-1] == 80.0


async def test_sonoff_rest_position_is_bundled_like_the_valve(
    hass: HomeAssistant, outdoor_sensor: str, room_sensor: str, freezer: FrozenDateTimeFactory
) -> None:
    """Scenario: SCN-CONTROL-018"""
    hass.states.async_set(FLOW_SENSOR, "40.0", {"device_class": "temperature"})
    entry = await setup_house(
        hass, {**HOUSE_WITH_LOAD, "flow_temperature_entity": FLOW_SENSOR}, [LIVING_ROOM]
    )
    room_id = next(iter(entry.subentries))
    await assign(hass, entry.entry_id, room_id, sonoff(hass), 2000.0)
    calls = Calls(hass)
    opening = "number.living_trv_valve_opening_degree"
    closing = "number.living_trv_valve_closing_degree"
    closing_writes: list[tuple[Any, float, float]] = []

    await switch(hass, True)
    for _ in range(8 * 60):
        report_room_temperature(hass, 23.0)
        await tick(hass, freezer, 60)
        for entity in (opening, closing):  # the device keeps what it was told
            if written := Calls.values(calls.number, entity, "value"):
                hass.states.async_set(entity, str(written[-1]), {"unit_of_measurement": "%"})
        closed = Calls.values(calls.number, closing, "value")
        if len(closed) > len(closing_writes):
            last_opening = Calls.values(calls.number, opening, "value")[-1]
            closing_writes.append((dt_util.utcnow(), closed[-1], last_opening))

    opened = Calls.values(calls.number, opening, "value")
    assert closing_writes[-1][1] > 80.0  # it did follow the plan below the minimum
    assert len(closing_writes) <= len(opened)
    for (earlier, _, _), (later, _, _) in pairwise(closing_writes[1:]):
        assert later - earlier >= timedelta(minutes=10)
    for _, closed_pct, opened_pct in closing_writes[1:]:
        assert closed_pct == pytest.approx(100.0 - min(20.0, round(opened_pct)))


async def test_switched_off_thermostat_is_switched_back_to_heat(
    hass: HomeAssistant, outdoor_sensor: str, room_sensor: str, freezer: FrozenDateTimeFactory
) -> None:
    """Scenario: SCN-CONTROL-016"""
    calls = await controlled_old_trv(hass, windows=True)
    modes = async_mock_service(hass, "climate", "set_hvac_mode")
    attributes = {"temperature": 22.5, "current_temperature": 22.0, "hvac_modes": ["heat", "off"]}
    hass.states.async_set(OLD_CLIMATE, "heat", attributes)
    await switch(hass, True)
    await tick(hass, freezer, 91)

    hass.states.async_set(WINDOW, "on", {"device_class": "window"})
    await tick(hass, freezer, 31)
    assert Calls.values(calls.climate, OLD_CLIMATE, "temperature")[-1] == 5.0
    hass.states.async_set(OLD_CLIMATE, "off", {**attributes, "temperature": 5.0})
    await tick(hass, freezer, 60)
    assert modes == []  # no heating wanted while the window is open

    written = len(calls.climate)
    hass.states.async_set(WINDOW, "off", {"device_class": "window"})
    await tick(hass, freezer, 11)

    assert [c.data["hvac_mode"] for c in modes] == ["heat"]
    assert Calls.values(calls.climate[written:], OLD_CLIMATE, "temperature")[-1] == 22.5


async def test_reset_device_settings_are_set_again(
    hass: HomeAssistant, outdoor_sensor: str, room_sensor: str, freezer: FrozenDateTimeFactory
) -> None:
    """Scenario: SCN-CONTROL-017"""
    hass.states.async_set(FLOW_SENSOR, "40.0", {"device_class": "temperature"})
    entry = await setup_house(
        hass, {**HOUSE_WITH_LOAD, "flow_temperature_entity": FLOW_SENSOR}, [LIVING_ROOM]
    )
    room_id = next(iter(entry.subentries))
    device_id = z2m_device(
        hass,
        "Living TRV",
        "SONOFF",
        "TRVZB",
        {
            "climate": ("climate", "heat"),
            "valve_opening_degree": ("number", "100", "%"),
            "valve_closing_degree": ("number", "100", "%"),
            "external_temperature_input": ("number", "20", "°C"),
            "temperature_sensor_select": ("select", "local_temperature"),
            "smart_temperature_control": ("switch", "on"),
            "temperature_accuracy": ("number", "-1", "°C"),
        },
    )
    await assign(hass, entry.entry_id, room_id, device_id, 2000.0)
    calls = Calls(hass)
    switches = async_mock_service(hass, "switch", "turn_off")
    select = "select.living_trv_temperature_sensor_select"
    external = "number.living_trv_external_temperature_input"
    logbook = async_capture_events(hass, "logbook_entry")
    await switch(hass, True)
    await tick(hass, freezer, 91)
    assert Calls.values(calls.select, select, "option") == ["remote_temperature"]
    assert Calls.values(calls.number, external, "value") == [19.5]
    # ACT-104: heat as soon as the room is 0.2 K below the setpoint, not 1 K.
    accuracy = "number.living_trv_temperature_accuracy"
    assert Calls.values(calls.number, accuracy, "value") == [-0.2]

    # The mocks do not change states: the device "never confirms" - no rewrite every minute.
    await tick(hass, freezer, 120)
    assert Calls.values(calls.select, select, "option") == ["remote_temperature"]
    assert len(switches) == 1

    # The write was lost (firmware update): the device reports its old value again. Retried,
    # but not before 10 minutes have passed since the last write.
    attributes = {"unit_of_measurement": "°C"}
    hass.states.async_set(accuracy, "-1", attributes)
    await tick(hass, freezer, 60)
    assert Calls.values(calls.number, accuracy, "value") == [-0.2]
    await tick(hass, freezer, 7 * 60)
    hass.states.async_set(accuracy, "-1", attributes)
    await tick(hass, freezer, 60)
    assert Calls.values(calls.number, accuracy, "value") == [-0.2, -0.2]
    hass.states.async_set(accuracy, "-0.2", attributes)  # now it took the value

    # The real device confirms our values ...
    hass.states.async_set(select, "remote_temperature")
    hass.states.async_set(external, "19.5", {"unit_of_measurement": "°C"})
    await tick(hass, freezer, 60)
    # ... and resets itself on a firmware update.
    hass.states.async_set(select, "local_temperature")
    hass.states.async_set(external, "0", {"unit_of_measurement": "°C"})
    await tick(hass, freezer, 61)

    assert Calls.values(calls.select, select, "option") == [
        "remote_temperature",
        "remote_temperature",
    ]
    # Sent at the start, after the retried accuracy, and after the reset.
    assert Calls.values(calls.number, external, "value") == [19.5, 19.5, 19.5]
    assert any("temperature_sensor_select" in e.data["message"] for e in logbook)


async def test_minimum_follows_the_opening_point(
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    outdoor_sensor: str,
    room_sensor: str,
    freezer: FrozenDateTimeFactory,
) -> None:
    """Scenario: SCN-HEAT-017"""
    hass.states.async_set(FLOW_SENSOR, "40.0", {"device_class": "temperature"})
    entry = await setup_house(
        hass, {**HOUSE_WITH_LOAD, "flow_temperature_entity": FLOW_SENSOR}, [LIVING_ROOM]
    )
    room_id = next(iter(entry.subentries))
    # A large radiator: the feed-forward is just above the opening point.
    await assign(hass, entry.entry_id, room_id, sonoff(hass), 10000.0)
    calls = Calls(hass)
    opening = "number.living_trv_valve_opening_degree"
    closing = "number.living_trv_valve_closing_degree"

    async def minutes(count: int, room_c: float) -> None:
        for _ in range(count):
            report_room_temperature(hass, room_c)
            await tick(hass, freezer, 60)
            for entity in (opening, closing):  # the device keeps what it was told
                if written := Calls.values(calls.number, entity, "value"):
                    hass.states.async_set(entity, str(written[-1]), {"unit_of_measurement": "%"})

    runtime = entry.runtime_data
    await runtime.async_set_override(ControlSetting.MIN_VALVE_OPENING, 0.0)
    await switch(hass, True)
    await minutes(12 * 60, 20.45)  # within the dead band: no relaxing, the integral sinks
    assert float(hass.states.get(PLANNED_VALVE).state) == 10.0
    assert "min_opening" in hass.states.get(PLANNED_VALVE).attributes["limits"]
    assert Calls.values(calls.number, opening, "value")[-1] == 0.0
    assert Calls.values(calls.number, closing, "value")[-1] == 100.0

    await runtime.async_set_override(ControlSetting.MIN_VALVE_OPENING, 10.0)
    await minutes(2, 20.45)
    assert Calls.values(calls.number, opening, "value")[-1] == 20.0
    assert Calls.values(calls.number, closing, "value")[-1] == 80.0

    # A value stored under the former, absolute meaning is converted once.
    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()
    hass_storage[f"{DOMAIN}.{entry.entry_id}"] = {
        "version": 1,
        "key": f"{DOMAIN}.{entry.entry_id}",
        "data": {"overrides": {"min_valve_opening": 25.0}},
    }
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert hass.states.get("number.home_minimum_opening_above_opening_point").state == "15.0"
