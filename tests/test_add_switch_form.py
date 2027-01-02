"""Tests for the Add form ("Create virtual switch" on RolePlug's page), driven the way the UI drives it."""

from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import area_registry

from custom_components.roleplug.settings_keys import (
    AREA,
    ICON,
    NAME,
    PLUGS,
    POWER_SENSORS,
    RUNNING_ABOVE_WATTS,
    RUNNING_FOR_SECONDS,
    SCHEDULE_SWITCH,
    SHOW_AS,
    SHOW_AS_LIGHT,
    SHOWS_ON_WHEN,
    SHOWS_ON_WHEN_ANY_PLUG_IS_ON,
    STOPPED_FOR_SECONDS,
    TRACK_ENERGY,
    TRACK_RUNNING,
)

from .fake_plugs import PLUG_A, PLUG_B, add_fake_plugs
from .fake_plugs import POWER_SENSOR as FAKE_POWER_SENSOR
from .roleplug_setup import answer, roleplug_entry, start_adding

PORCH = "Porch Lights"
STRING_LIGHTS_ICON = "mdi:string-lights"
PORCH_SCHEDULE = "switch.porch_lights_automatic_schedule"
RUNNING_ABOVE = 20
RUNNING_FOR = 5
NO_EXTRAS = {
    TRACK_RUNNING: False,
    TRACK_ENERGY: False,
    RUNNING_ABOVE_WATTS: RUNNING_ABOVE,
    RUNNING_FOR_SECONDS: RUNNING_FOR,
    STOPPED_FOR_SECONDS: 0,
    SCHEDULE_SWITCH: False,
}


async def add_porch_lights(hass: HomeAssistant, extras: dict | None = None):
    """Fill in all three steps. Returns the final result."""
    result = await start_adding(hass)
    result = await answer(hass, result, {NAME: PORCH, SHOW_AS: SHOW_AS_LIGHT})
    result = await answer(hass, result, {PLUGS: [PLUG_A, PLUG_B], SHOWS_ON_WHEN: SHOWS_ON_WHEN_ANY_PLUG_IS_ON})
    return await answer(hass, result, extras or NO_EXTRAS)


async def test_three_steps_create_one_virtual_switch(hass: HomeAssistant):
    await add_fake_plugs(hass, PLUG_A, PLUG_B)
    result = await add_porch_lights(hass)

    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == PORCH
    await hass.async_block_till_done()
    (saved,) = roleplug_entry(hass).subentries.values()
    assert saved.title == PORCH
    assert saved.data[SHOW_AS] == SHOW_AS_LIGHT
    assert saved.data[PLUGS] == [PLUG_A, PLUG_B]
    assert hass.states.get("light.porch_lights") is not None


async def test_steps_come_in_order_basics_plugs_extras(hass: HomeAssistant):
    result = await start_adding(hass)
    assert result["step_id"] == "user"
    result = await answer(hass, result, {NAME: PORCH, SHOW_AS: SHOW_AS_LIGHT})
    assert result["step_id"] == "add_plugs"


async def finish_adding(hass: HomeAssistant, result, name: str) -> None:
    """After an error in the first step: the corrected form goes on, and the switch is made."""
    assert result["step_id"] == "add_plugs"
    result = await answer(hass, result, {PLUGS: [PLUG_A], SHOWS_ON_WHEN: SHOWS_ON_WHEN_ANY_PLUG_IS_ON})
    result = await answer(hass, result, NO_EXTRAS)
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == name
    await hass.async_block_till_done()


async def test_empty_name_is_refused_until_there_is_one(hass: HomeAssistant):
    await add_fake_plugs(hass, PLUG_A)
    result = await start_adding(hass)
    result = await answer(hass, result, {NAME: "   ", SHOW_AS: SHOW_AS_LIGHT})
    assert result["step_id"] == "user"
    assert result["errors"] == {NAME: "name_is_empty"}
    result = await answer(hass, result, {NAME: PORCH, SHOW_AS: SHOW_AS_LIGHT})
    await finish_adding(hass, result, PORCH)


async def test_an_icon_and_area_cleared_after_an_error_stay_cleared(hass: HomeAssistant):
    await add_fake_plugs(hass, PLUG_A)
    garden = area_registry.async_get(hass).async_create("Garden")
    result = await start_adding(hass)
    result = await answer(
        hass, result, {NAME: "   ", SHOW_AS: SHOW_AS_LIGHT, ICON: STRING_LIGHTS_ICON, AREA: garden.id}
    )
    result = await answer(hass, result, {NAME: PORCH, SHOW_AS: SHOW_AS_LIGHT})
    await finish_adding(hass, result, PORCH)
    (saved,) = roleplug_entry(hass).subentries.values()
    assert ICON not in saved.data
    assert AREA not in saved.data


async def test_second_switch_with_the_same_name_is_refused_until_it_has_its_own(hass: HomeAssistant):
    await add_fake_plugs(hass, PLUG_A, PLUG_B)
    await add_porch_lights(hass)
    result = await start_adding(hass)
    result = await answer(hass, result, {NAME: PORCH.upper(), SHOW_AS: SHOW_AS_LIGHT})
    assert result["errors"] == {NAME: "name_is_taken"}
    result = await answer(hass, result, {NAME: "Tree", SHOW_AS: SHOW_AS_LIGHT})
    await finish_adding(hass, result, "Tree")


async def test_a_plug_already_used_by_another_switch_can_be_shared(hass: HomeAssistant):
    await add_fake_plugs(hass, PLUG_A, PLUG_B)
    await add_porch_lights(hass)
    result = await start_adding(hass)
    result = await answer(hass, result, {NAME: "Tree", SHOW_AS: SHOW_AS_LIGHT})
    result = await answer(hass, result, {PLUGS: [PLUG_B], SHOWS_ON_WHEN: SHOWS_ON_WHEN_ANY_PLUG_IS_ON})
    assert result["step_id"] == "add_extras"


async def test_the_extras_step_shows_the_shared_explanations(hass: HomeAssistant):
    await add_fake_plugs(hass, PLUG_A)
    result = await start_adding(hass)
    result = await answer(hass, result, {NAME: PORCH, SHOW_AS: SHOW_AS_LIGHT})
    result = await answer(hass, result, {PLUGS: [PLUG_A], SHOWS_ON_WHEN: SHOWS_ON_WHEN_ANY_PLUG_IS_ON})
    shown = result["description_placeholders"]
    assert "power sensor" in shown["running"]
    assert PORCH in shown["schedule"] and "{" not in shown["schedule"]
    assert "Unavailable" in shown["in_service"]


async def test_running_without_a_sensor_is_refused_until_one_is_chosen(hass: HomeAssistant):
    await add_fake_plugs(hass, PLUG_A, PLUG_B)
    result = await add_porch_lights(hass, {**NO_EXTRAS, TRACK_RUNNING: True})
    assert result["step_id"] == "add_extras"
    assert result["errors"] == {POWER_SENSORS: "no_power_sensor_chosen"}
    result = await answer(hass, result, {**NO_EXTRAS, TRACK_RUNNING: True, POWER_SENSORS: [FAKE_POWER_SENSOR]})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["data"][POWER_SENSORS] == [FAKE_POWER_SENSOR]


async def test_energy_without_a_sensor_is_refused_until_it_is_turned_off(hass: HomeAssistant):
    await add_fake_plugs(hass, PLUG_A, PLUG_B)
    result = await add_porch_lights(hass, {**NO_EXTRAS, TRACK_ENERGY: True})
    assert result["errors"] == {POWER_SENSORS: "no_power_sensor_chosen"}
    result = await answer(hass, result, NO_EXTRAS)
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["data"][TRACK_ENERGY] is False


async def test_running_and_energy_add_running_power_and_energy(hass: HomeAssistant):
    await add_fake_plugs(hass, PLUG_A, PLUG_B)
    await add_porch_lights(
        hass, {**NO_EXTRAS, TRACK_RUNNING: True, TRACK_ENERGY: True, POWER_SENSORS: [FAKE_POWER_SENSOR]}
    )
    await hass.async_block_till_done()
    assert hass.states.get("binary_sensor.porch_lights_running") is not None
    assert hass.states.get("sensor.porch_lights_power") is not None
    assert hass.states.get("sensor.porch_lights_energy") is not None


ICON_ATTRIBUTE = "icon"


async def test_icon_chosen_when_adding_is_shown_on_the_switch(hass: HomeAssistant):
    await add_fake_plugs(hass, PLUG_A)
    result = await start_adding(hass)
    result = await answer(hass, result, {NAME: PORCH, SHOW_AS: SHOW_AS_LIGHT, ICON: STRING_LIGHTS_ICON})
    result = await answer(hass, result, {PLUGS: [PLUG_A], SHOWS_ON_WHEN: SHOWS_ON_WHEN_ANY_PLUG_IS_ON})
    await answer(hass, result, NO_EXTRAS)
    await hass.async_block_till_done()
    assert hass.states.get("light.porch_lights").attributes[ICON_ATTRIBUTE] == STRING_LIGHTS_ICON


async def test_extras_step_names_the_schedule_toggle_to_check(hass: HomeAssistant):
    await add_fake_plugs(hass, PLUG_A, PLUG_B)
    result = await start_adding(hass)
    result = await answer(hass, result, {NAME: PORCH, SHOW_AS: SHOW_AS_LIGHT})
    result = await answer(hass, result, {PLUGS: [PLUG_A, PLUG_B], SHOWS_ON_WHEN: SHOWS_ON_WHEN_ANY_PLUG_IS_ON})
    assert PORCH_SCHEDULE in result["description_placeholders"]["schedule"]


async def test_a_switch_can_be_added_before_its_plugs(hass: HomeAssistant):
    """The role can exist before its plug does: it shows Unavailable until a plug is added."""
    result = await start_adding(hass)
    result = await answer(hass, result, {NAME: PORCH, SHOW_AS: SHOW_AS_LIGHT})
    result = await answer(hass, result, {SHOWS_ON_WHEN: SHOWS_ON_WHEN_ANY_PLUG_IS_ON})
    result = await answer(hass, result, NO_EXTRAS)
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    (saved,) = roleplug_entry(hass).subentries.values()
    assert saved.data[PLUGS] == []
    assert hass.states.get("light.porch_lights").state == "unavailable"


async def test_an_emptied_icon_is_left_out_not_saved_empty(hass: HomeAssistant):
    await add_fake_plugs(hass, PLUG_A)
    result = await start_adding(hass)
    result = await answer(hass, result, {NAME: PORCH, SHOW_AS: SHOW_AS_LIGHT, ICON: ""})
    await finish_adding(hass, result, PORCH)
    (saved,) = roleplug_entry(hass).subentries.values()
    assert ICON not in saved.data


async def test_an_icon_that_cannot_be_one_is_refused(hass: HomeAssistant):
    result = await start_adding(hass)
    result = await answer(hass, result, {NAME: PORCH, SHOW_AS: SHOW_AS_LIGHT, ICON: "pump"})
    assert result["step_id"] == "user"
    assert result["errors"] == {ICON: "icon_not_valid"}
