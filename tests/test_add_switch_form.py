"""Tests for the Add form, driven the way the Home Assistant UI drives it."""

from homeassistant import config_entries
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType

from custom_components.virtual_switches.settings_keys import (
    DOMAIN,
    NAME,
    PLUGS,
    POWER_MONITORING,
    POWER_SENSOR,
    RUNNING_ABOVE_WATTS,
    RUNNING_FOR_SECONDS,
    SCHEDULE_SWITCH,
    SHOW_AS,
    SHOW_AS_LIGHT,
    SHOWS_ON_WHEN,
    SHOWS_ON_WHEN_ANY_PLUG_IS_ON,
)

from .fake_plugs import PLUG_A, PLUG_B, POWER_SENSOR as FAKE_POWER_SENSOR, add_fake_plugs

PORCH = "Porch Lights"
RUNNING_ABOVE = 20
RUNNING_FOR = 5
NO_EXTRAS = {
    POWER_MONITORING: False,
    RUNNING_ABOVE_WATTS: RUNNING_ABOVE,
    RUNNING_FOR_SECONDS: RUNNING_FOR,
    SCHEDULE_SWITCH: False,
}


async def start_adding(hass: HomeAssistant):
    return await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )


async def add_porch_lights(hass: HomeAssistant, extras: dict | None = None):
    """Fill in all three steps. Returns the final result."""
    result = await start_adding(hass)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {NAME: PORCH, SHOW_AS: SHOW_AS_LIGHT}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {PLUGS: [PLUG_A, PLUG_B], SHOWS_ON_WHEN: SHOWS_ON_WHEN_ANY_PLUG_IS_ON}
    )
    return await hass.config_entries.flow.async_configure(result["flow_id"], extras or NO_EXTRAS)


async def test_three_steps_create_one_virtual_switch(hass: HomeAssistant):
    await add_fake_plugs(hass, PLUG_A, PLUG_B)
    result = await add_porch_lights(hass)

    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == PORCH
    assert result["data"] == {SHOW_AS: SHOW_AS_LIGHT}
    assert result["options"][PLUGS] == [PLUG_A, PLUG_B]
    await hass.async_block_till_done()
    assert hass.states.get("light.porch_lights") is not None


async def test_steps_come_in_order_basics_plugs_extras(hass: HomeAssistant):
    result = await start_adding(hass)
    assert result["step_id"] == "user"
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {NAME: PORCH, SHOW_AS: SHOW_AS_LIGHT}
    )
    assert result["step_id"] == "plugs"


async def test_empty_name_is_refused(hass: HomeAssistant):
    result = await start_adding(hass)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {NAME: "   ", SHOW_AS: SHOW_AS_LIGHT}
    )
    assert result["step_id"] == "user"
    assert result["errors"] == {NAME: "name_is_empty"}


async def test_second_switch_with_the_same_name_is_refused(hass: HomeAssistant):
    await add_fake_plugs(hass, PLUG_A, PLUG_B)
    await add_porch_lights(hass)
    result = await start_adding(hass)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {NAME: PORCH.upper(), SHOW_AS: SHOW_AS_LIGHT}
    )
    assert result["errors"] == {NAME: "name_is_taken"}


async def test_plug_already_used_by_another_switch_is_refused_and_named(hass: HomeAssistant):
    await add_fake_plugs(hass, PLUG_A, PLUG_B)
    await add_porch_lights(hass)
    result = await start_adding(hass)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {NAME: "Tree", SHOW_AS: SHOW_AS_LIGHT}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {PLUGS: [PLUG_B], SHOWS_ON_WHEN: SHOWS_ON_WHEN_ANY_PLUG_IS_ON}
    )
    assert result["errors"] == {PLUGS: "plug_is_used_elsewhere"}
    assert result["description_placeholders"] == {"plug": PLUG_B, "other_switch": PORCH}


async def test_power_monitoring_without_a_sensor_is_refused(hass: HomeAssistant):
    await add_fake_plugs(hass, PLUG_A, PLUG_B)
    result = await add_porch_lights(hass, {**NO_EXTRAS, POWER_MONITORING: True})
    assert result["step_id"] == "extras"
    assert result["errors"] == {POWER_SENSOR: "no_power_sensor_chosen"}


async def test_power_monitoring_adds_running_power_and_energy(hass: HomeAssistant):
    await add_fake_plugs(hass, PLUG_A, PLUG_B)
    await add_porch_lights(
        hass, {**NO_EXTRAS, POWER_MONITORING: True, POWER_SENSOR: FAKE_POWER_SENSOR}
    )
    await hass.async_block_till_done()
    assert hass.states.get("binary_sensor.porch_lights_running") is not None
    assert hass.states.get("sensor.porch_lights_power") is not None
    assert hass.states.get("sensor.porch_lights_energy") is not None
