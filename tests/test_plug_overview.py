"""Tests for the Plugs tab: every plug from its own side, and which plugs are assignable.

The Plugs tab lists each plug with the virtual switches it's assigned to and the
automations and scripts that switch it directly. Each plug can be made unassignable:
it's then left out when choosing plugs for a virtual switch, except by a switch that
already has it. New plugs are assignable.
"""

import pytest
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry
from homeassistant.setup import async_setup_component
from pytest_homeassistant.common import MockConfigEntry

from custom_components.roleplug.panel_api import ADD_CHOICES, LIST_PLUGS, SET_ASSIGNABLE
from custom_components.roleplug.plug_choices import STORE_KEY
from custom_components.roleplug.settings_keys import ICON, PLUGS, SHOW_AS, SHOW_AS_LIGHT

from .fake_plugs import PLUG_A, PLUG_B, add_fake_plugs
from .plug_devices import PLUG_MAKER, register_plug_with_sensors
from .roleplug_setup import create_switch, install_roleplug, open_section
from .test_panel import FIRST_MESSAGE_ID, ask, start_web_server

PORCH = "Porch Lights"
PATH = "Path Lights"
STRING_LIGHTS_ICON = "mdi:string-lights"
GONE_PLUG = "switch.plug_that_was_removed"
CHILD_LOCK = "switch.plug_a_child_lock"
WALL_PLUG = "wall_plug"
MORNING = "test_morning"
"""A made-up event to start the sample automation; a clock time would leave timers running."""
PLUG_A_IN_THE_MORNING = {
    "id": "plug_a_morning",
    "alias": "Plug A in the morning",
    "triggers": [{"trigger": "event", "event_type": MORNING}],
    "actions": [{"action": "switch.turn_on", "target": {"entity_id": PLUG_A}}],
}
ALL_OFF_SCRIPT = {"all_off": {"alias": "All off", "sequence": [{"action": "switch.turn_off", "target": {"entity_id": PLUG_A}}]}}


async def ask_for_plugs(hass: HomeAssistant, hass_ws_client) -> dict[str, dict]:
    """The Plugs tab's list, by entity id."""
    reply = await ask(hass, hass_ws_client, LIST_PLUGS)
    assert reply["success"], reply
    return {plug["entity_id"]: plug for plug in reply["result"]["plugs"]}


async def make_unassignable(hass: HomeAssistant, hass_ws_client, plug: str) -> None:
    reply = await ask(hass, hass_ws_client, SET_ASSIGNABLE, entity_id=plug, assignable=False)
    assert reply["success"], reply


async def offered_choices(hass: HomeAssistant, hass_ws_client, **fields) -> list[str]:
    reply = await ask(hass, hass_ws_client, ADD_CHOICES, **fields)
    return [plug["entity_id"] for plug in reply["result"]["plugs"]]


# ── The list ──────────────────────────────────────────────────────────────
async def test_lists_every_plug_with_the_switches_it_is_assigned_to(hass: HomeAssistant, hass_ws_client):
    await start_web_server(hass)
    await add_fake_plugs(hass, PLUG_A, PLUG_B)
    porch = await create_switch(hass, PORCH, [PLUG_A], **{SHOW_AS: SHOW_AS_LIGHT, ICON: STRING_LIGHTS_ICON})
    plugs = await ask_for_plugs(hass, hass_ws_client)
    assert plugs[PLUG_A]["switches"] == [{
        "id": porch, "name": PORCH, "icon": STRING_LIGHTS_ICON, "show_as": SHOW_AS_LIGHT,
        "in_service_entity_id": "switch.porch_lights_in_service",
    }]
    assert plugs[PLUG_B]["switches"] == []


async def test_a_plug_in_two_switches_lists_both(hass: HomeAssistant, hass_ws_client):
    await start_web_server(hass)
    await add_fake_plugs(hass, PLUG_A)
    await create_switch(hass, PORCH, [PLUG_A])
    await create_switch(hass, PATH, [PLUG_A])
    plugs = await ask_for_plugs(hass, hass_ws_client)
    assert sorted(owner["name"] for owner in plugs[PLUG_A]["switches"]) == [PATH, PORCH]


async def test_roleplugs_own_switches_are_not_plugs(hass: HomeAssistant, hass_ws_client):
    await start_web_server(hass)
    await add_fake_plugs(hass, PLUG_A)
    await create_switch(hass, PORCH, [PLUG_A])
    plugs = await ask_for_plugs(hass, hass_ws_client)
    assert "switch.porch_lights" not in plugs
    assert "switch.porch_lights_in_service" not in plugs


async def test_a_plugs_settings_switches_are_not_plugs(hass: HomeAssistant, hass_ws_client):
    """A plug's child lock or LED switch is a setting of the plug, not something to put behind a switch."""
    await start_web_server(hass)
    await install_roleplug(hass)
    entities = entity_registry.async_get(hass)
    entities.async_get_or_create("switch", PLUG_MAKER, "child_lock", suggested_object_id="plug_a_child_lock",
                                 entity_category=EntityCategory.CONFIG)
    hass.states.async_set(CHILD_LOCK, "off")
    assert CHILD_LOCK not in await ask_for_plugs(hass, hass_ws_client)
    assert CHILD_LOCK not in await offered_choices(hass, hass_ws_client)


async def test_an_assigned_plug_that_no_longer_exists_is_still_listed(hass: HomeAssistant, hass_ws_client):
    await start_web_server(hass)
    await create_switch(hass, PORCH, [GONE_PLUG])
    plugs = await ask_for_plugs(hass, hass_ws_client)
    assert plugs[GONE_PLUG]["name"] == GONE_PLUG
    assert [owner["name"] for owner in plugs[GONE_PLUG]["switches"]] == [PORCH]


async def test_gives_each_plugs_device_for_the_link_to_its_page(hass: HomeAssistant, hass_ws_client):
    await start_web_server(hass)
    await add_fake_plugs(hass, PLUG_B)
    await install_roleplug(hass)
    plug, _power, _energy = register_plug_with_sensors(hass, WALL_PLUG)
    hass.states.async_set(plug, "on")
    plugs = await ask_for_plugs(hass, hass_ws_client)
    assert plugs[plug]["device_id"] == entity_registry.async_get(hass).async_get(plug).device_id
    assert plugs[PLUG_B]["device_id"] is None


async def test_lists_the_automations_and_scripts_that_switch_a_plug_directly(hass: HomeAssistant, hass_ws_client):
    await start_web_server(hass)
    await add_fake_plugs(hass, PLUG_A, PLUG_B)
    await create_switch(hass, PORCH, [PLUG_A])
    assert await async_setup_component(hass, "automation", {"automation": [PLUG_A_IN_THE_MORNING]})
    assert await async_setup_component(hass, "script", {"script": ALL_OFF_SCRIPT})
    await hass.async_block_till_done()
    plugs = await ask_for_plugs(hass, hass_ws_client)
    assert [item["entity_id"] for item in plugs[PLUG_A]["used_by"]] == ["automation.plug_a_in_the_morning", "script.all_off"]
    assert plugs[PLUG_B]["used_by"] == plugs[PLUG_B]["watched_by"] == []


async def test_says_whether_node_red_is_set_up(hass: HomeAssistant, hass_ws_client):
    """Plugs switched from Node-RED can't be listed, so the page says so when it's there."""
    await start_web_server(hass)
    await install_roleplug(hass)
    assert (await ask(hass, hass_ws_client, LIST_PLUGS))["result"]["node_red"] is False
    MockConfigEntry(domain="nodered").add_to_hass(hass)
    assert (await ask(hass, hass_ws_client, LIST_PLUGS))["result"]["node_red"] is True


# ── Assignable ────────────────────────────────────────────────────────────
async def test_new_plugs_are_assignable(hass: HomeAssistant, hass_ws_client):
    await start_web_server(hass)
    await add_fake_plugs(hass, PLUG_A)
    await install_roleplug(hass)
    assert (await ask_for_plugs(hass, hass_ws_client))[PLUG_A]["assignable"] is True


async def test_an_unassignable_plug_is_not_offered_when_adding(hass: HomeAssistant, hass_ws_client):
    await start_web_server(hass)
    await add_fake_plugs(hass, PLUG_A, PLUG_B)
    await install_roleplug(hass)
    await make_unassignable(hass, hass_ws_client, PLUG_B)
    assert (await ask_for_plugs(hass, hass_ws_client))[PLUG_B]["assignable"] is False
    offered = await offered_choices(hass, hass_ws_client)
    assert PLUG_A in offered
    assert PLUG_B not in offered


async def test_a_switch_that_has_an_unassignable_plug_keeps_it_on_offer(hass: HomeAssistant, hass_ws_client):
    """Making a plug unassignable never takes it away from a switch that already has it."""
    await start_web_server(hass)
    await add_fake_plugs(hass, PLUG_A)
    porch = await create_switch(hass, PORCH, [PLUG_A])
    await make_unassignable(hass, hass_ws_client, PLUG_A)
    assert PLUG_A in await offered_choices(hass, hass_ws_client, switch_id=porch)
    assert PLUG_A not in await offered_choices(hass, hass_ws_client)


async def test_making_a_plug_assignable_again_offers_it_again(hass: HomeAssistant, hass_ws_client):
    await start_web_server(hass)
    await add_fake_plugs(hass, PLUG_A)
    await install_roleplug(hass)
    await make_unassignable(hass, hass_ws_client, PLUG_A)
    await ask(hass, hass_ws_client, SET_ASSIGNABLE, entity_id=PLUG_A, assignable=True)
    assert PLUG_A in await offered_choices(hass, hass_ws_client)


async def test_assignable_is_remembered(hass: HomeAssistant, hass_ws_client, hass_storage):
    await start_web_server(hass)
    await add_fake_plugs(hass, PLUG_A)
    await install_roleplug(hass)
    await make_unassignable(hass, hass_ws_client, PLUG_A)
    assert hass_storage[STORE_KEY]["data"]["not_assignable"] == [PLUG_A]


async def test_reconfigure_hides_unassignable_plugs_but_not_the_switches_own(hass: HomeAssistant, hass_ws_client):
    await start_web_server(hass)
    await add_fake_plugs(hass, PLUG_A, PLUG_B)
    porch = await create_switch(hass, PORCH, [PLUG_A])
    await make_unassignable(hass, hass_ws_client, PLUG_A)
    await make_unassignable(hass, hass_ws_client, PLUG_B)
    form = await open_section(hass, porch, PLUGS)
    plug_picker = next(value for key, value in form["data_schema"].schema.items() if key == PLUGS)
    hidden = plug_picker.config["exclude_entities"]
    assert PLUG_B in hidden
    assert PLUG_A not in hidden


@pytest.mark.expect_in_log("Unauthorized")
async def test_only_admins_can_change_assignable(hass: HomeAssistant, hass_ws_client, hass_read_only_access_token):
    await start_web_server(hass)
    await add_fake_plugs(hass, PLUG_A)
    await install_roleplug(hass)
    client = await hass_ws_client(hass, hass_read_only_access_token)
    await client.send_json({"id": FIRST_MESSAGE_ID, "type": SET_ASSIGNABLE, "entity_id": PLUG_A, "assignable": False})
    assert not (await client.receive_json())["success"]
    assert (await ask_for_plugs(hass, hass_ws_client))[PLUG_A]["assignable"] is True
