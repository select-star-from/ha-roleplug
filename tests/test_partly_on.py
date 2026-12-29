"""End-to-end tests: "Partly on", and turning the rest on or off. Christmas holds Tree (plug A) and Porch (plug B)."""

from homeassistant.const import STATE_OFF, STATE_ON, STATE_UNAVAILABLE
from homeassistant.core import HomeAssistant

from custom_components.roleplug.panel_api import SWITCH_DETAILS
from custom_components.roleplug.settings_keys import PLUGS, VIRTUAL_SWITCHES

from .fake_plugs import (
    PLUG_A,
    PLUG_B,
    PLUG_C,
    TURN_OFF,
    TURN_ON,
    add_fake_plugs,
    set_plug,
)
from .plug_devices import register_plug_with_sensors
from .roleplug_setup import change_switch, create_switch
from .test_groups_as_plugs import GROUP, add_group, press, state_of
from .test_panel import ask, start_web_server
from .test_switches_in_switches import (
    CHRISTMAS,
    CHRISTMAS_IN_SERVICE,
    CHRISTMAS_SWITCH,
    TREE_IN_SERVICE,
    christmas_with_tree_and_porch,
)

PARTLY_ON = "binary_sensor.christmas_partly_on"


async def test_it_is_on_only_while_some_are_on_and_some_are_off(hass: HomeAssistant):
    await christmas_with_tree_and_porch(hass)
    assert state_of(hass, PARTLY_ON) == STATE_OFF
    await press(hass, TURN_ON, PLUG_A)
    assert state_of(hass, PARTLY_ON) == STATE_ON
    attributes = hass.states.get(PARTLY_ON).attributes
    assert (attributes["plugs_on"], attributes["plugs_off"]) == ([PLUG_A], [PLUG_B])
    await press(hass, TURN_ON, PLUG_B)
    assert state_of(hass, PARTLY_ON) == STATE_OFF


async def test_turning_on_what_is_partly_on_brings_on_the_rest_without_turning_any_off(hass: HomeAssistant):
    """What the page's button, and a button on a dashboard, do."""
    switched, _ = await christmas_with_tree_and_porch(hass)
    await press(hass, TURN_ON, PLUG_A)
    assert state_of(hass, CHRISTMAS_SWITCH) == STATE_ON
    await press(hass, TURN_ON, CHRISTMAS_SWITCH)
    assert [state_of(hass, plug) for plug in (PLUG_A, PLUG_B)] == [STATE_ON, STATE_ON]
    assert not [told for told in switched if told[0] == TURN_OFF]


async def test_offline_plugs_and_those_out_of_service_do_not_make_it_partly_on(hass: HomeAssistant):
    await christmas_with_tree_and_porch(hass)
    await press(hass, TURN_ON, PLUG_A)
    await set_plug(hass, PLUG_B, STATE_UNAVAILABLE)
    assert state_of(hass, PARTLY_ON) == STATE_OFF
    await set_plug(hass, PLUG_B, STATE_OFF)
    assert state_of(hass, PARTLY_ON) == STATE_ON
    await press(hass, TURN_OFF, TREE_IN_SERVICE)
    assert state_of(hass, PARTLY_ON) == STATE_OFF
    await press(hass, TURN_ON, TREE_IN_SERVICE)
    await press(hass, TURN_OFF, CHRISTMAS_IN_SERVICE)
    assert state_of(hass, PARTLY_ON) == STATE_OFF


async def test_it_comes_and_goes_with_the_number_of_plugs(hass: HomeAssistant):
    _, ids = await christmas_with_tree_and_porch(hass)
    await change_switch(hass, ids[CHRISTMAS], **{VIRTUAL_SWITCHES: [], PLUGS: [PLUG_C]})
    assert hass.states.get(PARTLY_ON) is None
    await change_switch(hass, ids[CHRISTMAS], **{PLUGS: [PLUG_A, PLUG_C]})
    assert hass.states.get(PARTLY_ON) is not None


async def test_one_home_assistant_group_is_enough(hass: HomeAssistant):
    await add_fake_plugs(hass, PLUG_A, PLUG_B)
    await add_group(hass, GROUP, [PLUG_A, PLUG_B])
    await create_switch(hass, CHRISTMAS, [GROUP])
    await press(hass, TURN_ON, PLUG_A)
    assert state_of(hass, PARTLY_ON) == STATE_ON


async def test_the_page_is_told_which_entity_it_is_and_each_plugs_device(hass: HomeAssistant, hass_ws_client):
    await start_web_server(hass)
    plug, _, _ = register_plug_with_sensors(hass, "tree_plug")
    christmas = await create_switch(hass, CHRISTMAS, [plug, "switch.no_device"])
    details = (await ask(hass, hass_ws_client, SWITCH_DETAILS, switch_id=christmas))["result"]
    assert details["entities"]["partly_on"] == PARTLY_ON
    with_device, without = details["plugs"]
    assert with_device["device_id"]
    assert without["device_id"] is None
