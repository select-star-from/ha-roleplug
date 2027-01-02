"""Tests for the RolePlug page in Home Assistant's sidebar, and the data it reads.

The page itself is JavaScript (custom_components/roleplug/panel/). These tests check
what Home Assistant's side provides: the sidebar entry, the page's file, and the
"roleplug/switches" command the page asks for its list of virtual switches.
"""

import json
from http import HTTPStatus
from pathlib import Path

import pytest
from homeassistant.components import frontend
from homeassistant.config_entries import ConfigEntryDisabler
from homeassistant.core import HomeAssistant
from homeassistant.helpers import area_registry, device_registry, entity_registry
from homeassistant.setup import async_setup_component
from pytest_homeassistant.common import async_capture_events

from custom_components.roleplug.panel import (
    ICONS_FILE,
    PANEL_FILE,
    PANEL_URL_PATH,
    SIDEBAR_ICON,
    fingerprint_of,
    served_address,
)
from custom_components.roleplug.panel_api import (
    ADD_CHOICES,
    ADD_SWITCH,
    DELETE_SWITCH,
    ENTITY_ID_CHANGES,
    LIST_SWITCHES,
    PLUG_POWER_SENSORS,
    SWITCH_DETAILS,
    TEXTS,
    UPDATE_SWITCH,
)
from custom_components.roleplug.plug_choices import name_of_plug
from custom_components.roleplug.plug_details import describe_plug
from custom_components.roleplug.settings_keys import (
    AREA,
    DOMAIN,
    ICON,
    IN_SERVICE_FROM,
    IN_SERVICE_UNTIL,
    NAME,
    PLUGS,
    POWER_SENSORS,
    SCHEDULE_SWITCH,
    SHOW_AS,
    SHOW_AS_LIGHT,
    SHOW_AS_SWITCH,
    SHOWS_ON_WHEN,
    SHOWS_ON_WHEN_ANY_PLUG_IS_ON,
    TRACK_ENERGY,
    TRACK_RUNNING,
)

from .fake_plugs import PLUG_A, PLUG_B, add_fake_plugs
from .fake_plugs import POWER_SENSOR as FAKE_POWER_SENSOR
from .plug_devices import register_plug_with_sensors
from .roleplug_setup import (
    change_switch,
    create_switch,
    install_roleplug,
    roleplug_entry,
    settings_of,
)

PORCH = "Porch Lights"
DEHUMIDIFIER = "Dehumidifier"
BACKYARD = "Backyard"
STRING_LIGHTS_ICON = "mdi:string-lights"
FIRST_MESSAGE_ID = 1
NO_SWITCHES = 0


async def start_web_server(hass: HomeAssistant) -> None:
    """The page and its command need Home Assistant's web server, as in a real install."""
    assert await async_setup_component(hass, "http", {})
    assert await async_setup_component(hass, "websocket_api", {})


async def ask(hass: HomeAssistant, hass_ws_client, command: str, **fields) -> dict:
    """Send one command the way the page does, and return Home Assistant's whole reply."""
    client = await hass_ws_client(hass)
    await client.send_json({"id": FIRST_MESSAGE_ID, "type": command, **fields})
    return await client.receive_json()


async def ask_for_switches(hass: HomeAssistant, hass_ws_client) -> list[dict]:
    reply = await ask(hass, hass_ws_client, LIST_SWITCHES)
    assert reply["success"], reply
    return reply["result"]["switches"]


async def test_installing_roleplug_adds_its_page_to_the_sidebar(hass: HomeAssistant):
    await start_web_server(hass)
    await install_roleplug(hass)
    assert frontend.async_panel_exists(hass, PANEL_URL_PATH)
    panel = hass.data[frontend.DATA_PANELS][PANEL_URL_PATH]
    assert panel.require_admin
    assert panel.config_panel_domain == DOMAIN


async def test_removing_roleplug_removes_its_page(hass: HomeAssistant):
    await start_web_server(hass)
    entry = await install_roleplug(hass)
    await hass.config_entries.async_remove(entry.entry_id)
    assert not frontend.async_panel_exists(hass, PANEL_URL_PATH)


async def test_disabling_roleplug_removes_its_page_and_enabling_brings_it_back(hass: HomeAssistant):
    await start_web_server(hass)
    entry = await install_roleplug(hass)
    await hass.config_entries.async_set_disabled_by(entry.entry_id, ConfigEntryDisabler.USER)
    assert not frontend.async_panel_exists(hass, PANEL_URL_PATH)
    await hass.config_entries.async_set_disabled_by(entry.entry_id, None)
    assert frontend.async_panel_exists(hass, PANEL_URL_PATH)


async def test_saving_a_switch_never_takes_the_page_away(hass: HomeAssistant):
    """Even for a moment: Home Assistant would send whoever is looking at it to their dashboard."""
    await start_web_server(hass)
    await add_fake_plugs(hass, PLUG_A)
    await install_roleplug(hass)
    changes_to_the_sidebar = async_capture_events(hass, frontend.EVENT_PANELS_UPDATED)
    switch_id = await create_switch(hass, PORCH, [PLUG_A])
    await change_switch(hass, switch_id, **{PLUGS: []})
    hass.config_entries.async_remove_subentry(roleplug_entry(hass), switch_id)
    await hass.async_block_till_done()
    assert changes_to_the_sidebar == []
    assert frontend.async_panel_exists(hass, PANEL_URL_PATH)


async def test_the_sidebar_shows_roleplugs_own_icon(hass: HomeAssistant):
    await start_web_server(hass)
    await install_roleplug(hass)
    assert hass.data[frontend.DATA_PANELS][PANEL_URL_PATH].sidebar_icon == SIDEBAR_ICON == "roleplug:logo"


def scripts_on_every_page(hass: HomeAssistant) -> set[str]:
    return set(hass.data[frontend.DATA_EXTRA_MODULE_URL].urls)


async def test_every_page_loads_roleplugs_icon(hass: HomeAssistant):
    """The icon has to be known on every page, not just RolePlug's, for the sidebar to show it."""
    await start_web_server(hass)
    await install_roleplug(hass)
    assert served_address(hass, ICONS_FILE) in scripts_on_every_page(hass)


async def test_the_icon_comes_and_goes_with_the_page(hass: HomeAssistant):
    await start_web_server(hass)
    entry = await install_roleplug(hass)
    await hass.config_entries.async_set_disabled_by(entry.entry_id, ConfigEntryDisabler.USER)
    assert not scripts_on_every_page(hass)
    await hass.config_entries.async_set_disabled_by(entry.entry_id, None)
    assert scripts_on_every_page(hass) == {served_address(hass, ICONS_FILE)}
    await hass.config_entries.async_remove(entry.entry_id)
    assert not scripts_on_every_page(hass)


async def test_a_disabled_roleplug_can_be_deleted(hass: HomeAssistant):
    await start_web_server(hass)
    entry = await install_roleplug(hass)
    await hass.config_entries.async_set_disabled_by(entry.entry_id, ConfigEntryDisabler.USER)
    await hass.config_entries.async_remove(entry.entry_id)
    assert roleplug_entry(hass) is None


async def test_the_icon_file_is_served(hass: HomeAssistant, hass_client):
    await start_web_server(hass)
    await install_roleplug(hass)
    client = await hass_client()
    response = await client.get(served_address(hass, ICONS_FILE))
    assert response.status == HTTPStatus.OK


async def test_the_page_loads_from_an_address_that_changes_with_its_files(hass: HomeAssistant):
    """Browsers keep page files they've seen; a new address whenever a file changes means
    they always load the current ones, after an update or a hand-copied folder alike."""
    await start_web_server(hass)
    await install_roleplug(hass)
    panel = hass.data[frontend.DATA_PANELS][PANEL_URL_PATH]
    assert panel.config["_panel_custom"]["module_url"] == served_address(hass, PANEL_FILE)
    assert panel.config["_panel_custom"]["handle_safe_area"] is True  # the page's own styles keep clear of a notch


PAGE_FILES = [("roleplug-panel.js", b"one"), ("switch-list.js", b"two")]
CHANGED_ONE_FILE = [("roleplug-panel.js", b"one"), ("switch-list.js", b"two, changed")]


def test_the_fingerprint_changes_when_any_page_file_changes():
    assert fingerprint_of(PAGE_FILES) == fingerprint_of(list(PAGE_FILES))
    assert fingerprint_of(PAGE_FILES) != fingerprint_of(CHANGED_ONE_FILE)


async def test_the_page_file_is_served(hass: HomeAssistant, hass_client):
    await start_web_server(hass)
    await install_roleplug(hass)
    client = await hass_client()
    response = await client.get(served_address(hass, PANEL_FILE))
    assert response.status == HTTPStatus.OK


async def test_page_lists_every_switch_with_what_it_shows(hass: HomeAssistant, hass_ws_client):
    await start_web_server(hass)
    await add_fake_plugs(hass, PLUG_A, PLUG_B)
    backyard = area_registry.async_get(hass).async_create(BACKYARD)
    porch_id = await create_switch(
        hass,
        PORCH,
        [PLUG_A, PLUG_B],
        **{SHOW_AS: SHOW_AS_LIGHT, AREA: backyard.id, ICON: STRING_LIGHTS_ICON},
    )
    dehumidifier_id = await create_switch(
        hass, DEHUMIDIFIER, [PLUG_A], **{TRACK_RUNNING: True, POWER_SENSORS: [FAKE_POWER_SENSOR]}
    )

    switches = {switch["id"]: switch for switch in await ask_for_switches(hass, hass_ws_client)}

    porch = switches[porch_id]
    porch_device = device_registry.async_get(hass).async_get_device_by_identifier(
        (DOMAIN, porch_id), roleplug_entry(hass).entry_id
    )
    assert porch["name"] == PORCH
    assert porch["entity_id"] == "light.porch_lights"
    assert porch["in_service_entity_id"] == "switch.porch_lights_in_service"
    assert porch["show_as"] == SHOW_AS_LIGHT
    assert porch["plugs"] == [PLUG_A, PLUG_B]
    assert porch["area"] == BACKYARD
    assert porch["icon"] == STRING_LIGHTS_ICON
    assert porch["device_id"] == porch_device.id
    assert porch["track_running"] is False
    assert porch["track_energy"] is False
    assert switches[dehumidifier_id]["track_running"] is True
    assert switches[dehumidifier_id]["track_energy"] is False


async def test_page_shows_the_entity_id_even_after_it_was_changed_by_hand(
    hass: HomeAssistant, hass_ws_client
):
    """Someone renamed the entity id in Home Assistant's settings: the page follows it."""
    await start_web_server(hass)
    await add_fake_plugs(hass, PLUG_A)
    porch_id = await create_switch(hass, PORCH, [PLUG_A])
    entity_registry.async_get(hass).async_update_entity(
        "switch.porch_lights", new_entity_id="switch.front_porch"
    )
    await hass.async_block_till_done()
    (porch,) = [s for s in await ask_for_switches(hass, hass_ws_client) if s["id"] == porch_id]
    assert porch["entity_id"] == "switch.front_porch"


# ── Adding a switch from the page ─────────────────────────────────────────
FOUNTAIN = "Garden Fountain"
NEW_FOUNTAIN = {
    NAME: FOUNTAIN,
    SHOW_AS: SHOW_AS_SWITCH,
    PLUGS: [PLUG_A],
    SHOWS_ON_WHEN: SHOWS_ON_WHEN_ANY_PLUG_IS_ON,
    TRACK_RUNNING: False,
    TRACK_ENERGY: False,
    SCHEDULE_SWITCH: False,
}
FOUNTAIN_SWITCH = "switch.garden_fountain"


async def test_add_choices_offer_real_plugs_but_not_roleplugs_own_switches(hass: HomeAssistant, hass_ws_client):
    await start_web_server(hass)
    await add_fake_plugs(hass, PLUG_A, PLUG_B)
    await create_switch(hass, PORCH, [PLUG_A])
    reply = await ask(hass, hass_ws_client, ADD_CHOICES)
    offered = [plug["entity_id"] for plug in reply["result"]["plugs"]]
    assert PLUG_A in offered
    assert PLUG_B in offered
    assert "switch.porch_lights" not in offered
    assert "switch.porch_lights_in_service" not in offered
    assert reply["result"]["names_taken"] == [PORCH]


async def test_add_choices_say_what_kind_each_plug_is(hass: HomeAssistant, hass_ws_client):
    await start_web_server(hass)
    plug, *_ = register_plug_with_sensors(hass, "plug_a")
    hass.states.async_set(plug, "on")
    await add_fake_plugs(hass, PLUG_B)
    await install_roleplug(hass)
    reply = await ask(hass, hass_ws_client, ADD_CHOICES)
    offered = {each["entity_id"]: each for each in reply["result"]["plugs"]}
    assert offered[plug] == {"entity_id": plug, "name": name_of_plug(hass, plug), "is_group": False, **describe_plug(hass, plug)}
    assert (offered[plug]["measures_power"], offered[PLUG_B]["measures_power"]) == (True, False)


async def test_add_choices_include_the_areas(hass: HomeAssistant, hass_ws_client):
    await start_web_server(hass)
    backyard = area_registry.async_get(hass).async_create(BACKYARD)
    await install_roleplug(hass)
    reply = await ask(hass, hass_ws_client, ADD_CHOICES)
    assert {"area_id": backyard.id, "name": BACKYARD} in reply["result"]["areas"]


async def test_page_finds_the_power_sensor_of_the_chosen_plug(hass: HomeAssistant, hass_ws_client):
    await start_web_server(hass)
    await install_roleplug(hass)
    plug, power_sensor, _energy_sensor = register_plug_with_sensors(hass, "plug_d")
    reply = await ask(hass, hass_ws_client, PLUG_POWER_SENSORS, plugs=[plug])
    assert reply["result"]["sensors"] == [power_sensor]


async def test_page_adds_a_virtual_switch(hass: HomeAssistant, hass_ws_client):
    await start_web_server(hass)
    await add_fake_plugs(hass, PLUG_A)
    await install_roleplug(hass)
    reply = await ask(hass, hass_ws_client, ADD_SWITCH, settings=NEW_FOUNTAIN)
    await hass.async_block_till_done()
    switch_id = reply["result"]["switch_id"]
    assert settings_of(hass, switch_id)[NAME] == FOUNTAIN
    assert hass.states.get(FOUNTAIN_SWITCH) is not None


async def test_page_refuses_a_name_already_taken(hass: HomeAssistant, hass_ws_client):
    await start_web_server(hass)
    await add_fake_plugs(hass, PLUG_A)
    await create_switch(hass, FOUNTAIN, [PLUG_A])
    reply = await ask(hass, hass_ws_client, ADD_SWITCH, settings=NEW_FOUNTAIN)
    assert reply["result"] == {"problems": {NAME: "name_is_taken"}}


async def test_page_refuses_running_without_a_power_sensor(hass: HomeAssistant, hass_ws_client):
    await start_web_server(hass)
    await add_fake_plugs(hass, PLUG_A)
    await install_roleplug(hass)
    reply = await ask(hass, hass_ws_client, ADD_SWITCH, settings={**NEW_FOUNTAIN, TRACK_RUNNING: True})
    assert reply["result"] == {"problems": {POWER_SENSORS: "no_power_sensor_chosen"}}


@pytest.mark.expect_in_log("Unauthorized")
async def test_only_admins_can_add_from_the_page(
    hass: HomeAssistant, hass_ws_client, hass_read_only_access_token
):
    await start_web_server(hass)
    await add_fake_plugs(hass, PLUG_A)
    await install_roleplug(hass)
    client = await hass_ws_client(hass, hass_read_only_access_token)
    await client.send_json({"id": FIRST_MESSAGE_ID, "type": ADD_SWITCH, "settings": NEW_FOUNTAIN})
    reply = await client.receive_json()
    assert not reply["success"]
    assert len(roleplug_entry(hass).subentries) == NO_SWITCHES


# ── One switch's own page ─────────────────────────────────────────────────
CHRISTMAS = "Christmas Lights"
VALENTINES = "Valentine's Lights"
UNKNOWN_SWITCH = "no_such_switch"


async def test_switch_page_gets_its_entities_settings_and_plugs(hass: HomeAssistant, hass_ws_client):
    await start_web_server(hass)
    await add_fake_plugs(hass, PLUG_A, PLUG_B)
    porch_id = await create_switch(
        hass, PORCH, [PLUG_A], **{SCHEDULE_SWITCH: True, TRACK_ENERGY: True, POWER_SENSORS: [FAKE_POWER_SENSOR]}
    )
    reply = await ask(hass, hass_ws_client, SWITCH_DETAILS, switch_id=porch_id)
    details = reply["result"]
    assert details["name"] == PORCH
    assert details["entities"] == {
        "automatic_schedule": "switch.porch_lights_automatic_schedule",
        "running": None,
        "partly_on": None,
        "power": "sensor.porch_lights_power",
        "energy": "sensor.porch_lights_energy",
        "energy_this_season": None,  # no first day
    }
    assert details["settings"][POWER_SENSORS] == [FAKE_POWER_SENSOR]
    assert details["plugs"] == [{"entity_id": PLUG_A, "device_id": None, "is_group": False, "loops_back": False, "shared_with": []}]
    assert details["used_by"] == []
    assert details["schedule_checked_by"] == []
    assert details["node_red"] is False


async def test_switch_page_shows_who_shares_each_plug(hass: HomeAssistant, hass_ws_client):
    await start_web_server(hass)
    await add_fake_plugs(hass, PLUG_A)
    christmas_id = await create_switch(hass, CHRISTMAS, [PLUG_A])
    valentines_id = await create_switch(hass, VALENTINES, [PLUG_A])
    reply = await ask(hass, hass_ws_client, SWITCH_DETAILS, switch_id=christmas_id)
    (plug,) = reply["result"]["plugs"]
    assert plug["shared_with"] == [{
        "id": valentines_id,
        "name": VALENTINES,
        "in_service_entity_id": "switch.valentine_s_lights_in_service",
        "inside": [],
    }]


async def test_switch_page_for_a_switch_that_no_longer_exists(hass: HomeAssistant, hass_ws_client):
    await start_web_server(hass)
    await install_roleplug(hass)
    reply = await ask(hass, hass_ws_client, SWITCH_DETAILS, switch_id=UNKNOWN_SWITCH)
    assert not reply["success"]
    assert reply["error"]["code"] == "not_found"


@pytest.mark.parametrize(
    ("command", "fields"),
    [(UPDATE_SWITCH, {"settings": {NAME: FOUNTAIN}}), (DELETE_SWITCH, {}), (ENTITY_ID_CHANGES, {})],
)
async def test_page_cannot_change_a_switch_that_no_longer_exists(
    hass: HomeAssistant, hass_ws_client, command: str, fields: dict
):
    """E.g. deleted in another tab."""
    await start_web_server(hass)
    await install_roleplug(hass)
    reply = await ask(hass, hass_ws_client, command, switch_id=UNKNOWN_SWITCH, **fields)
    assert reply["error"]["code"] == "not_found"



async def test_page_adds_a_switch_with_no_plugs_yet(hass: HomeAssistant, hass_ws_client):
    await start_web_server(hass)
    await install_roleplug(hass)
    reply = await ask(hass, hass_ws_client, ADD_SWITCH, settings={**NEW_FOUNTAIN, PLUGS: []})
    await hass.async_block_till_done()
    assert "switch_id" in reply["result"]
    assert hass.states.get(FOUNTAIN_SWITCH).state == "unavailable"


# ── Changing a switch's setup from its page ───────────────────────────────
NEW_NAME = "Fountain Pump"
TAKEN_NAME = PORCH


async def test_page_changes_the_name_and_area_but_not_the_entity_id(hass: HomeAssistant, hass_ws_client):
    await start_web_server(hass)
    await add_fake_plugs(hass, PLUG_A)
    switch_id = await create_switch(hass, FOUNTAIN, [PLUG_A])
    area = area_registry.async_get(hass).async_create(BACKYARD)
    reply = await ask(hass, hass_ws_client, UPDATE_SWITCH, switch_id=switch_id, settings={NAME: NEW_NAME, AREA: area.id})
    await hass.async_block_till_done()
    assert reply["result"] == {"saved": True}
    assert settings_of(hass, switch_id)[NAME] == NEW_NAME
    assert settings_of(hass, switch_id)[AREA] == area.id
    assert hass.states.get(FOUNTAIN_SWITCH).attributes["friendly_name"] == NEW_NAME


async def test_page_removes_every_plug(hass: HomeAssistant, hass_ws_client):
    await start_web_server(hass)
    await add_fake_plugs(hass, PLUG_A)
    switch_id = await create_switch(hass, FOUNTAIN, [PLUG_A])
    await ask(hass, hass_ws_client, UPDATE_SWITCH, switch_id=switch_id, settings={PLUGS: []})
    await hass.async_block_till_done()
    assert settings_of(hass, switch_id)[PLUGS] == []
    assert hass.states.get(FOUNTAIN_SWITCH).state == "unavailable"


async def test_page_clears_the_power_sensor(hass: HomeAssistant, hass_ws_client):
    await start_web_server(hass)
    await add_fake_plugs(hass, PLUG_A)
    switch_id = await create_switch(hass, FOUNTAIN, [PLUG_A], **{POWER_SENSORS: [FAKE_POWER_SENSOR]})
    await ask(hass, hass_ws_client, UPDATE_SWITCH, switch_id=switch_id, settings={POWER_SENSORS: []})
    await hass.async_block_till_done()
    assert POWER_SENSORS not in settings_of(hass, switch_id)


async def test_page_change_is_checked_like_the_add(hass: HomeAssistant, hass_ws_client):
    await start_web_server(hass)
    await add_fake_plugs(hass, PLUG_A)
    await create_switch(hass, TAKEN_NAME, [PLUG_A])
    switch_id = await create_switch(hass, FOUNTAIN, [PLUG_A])
    reply = await ask(hass, hass_ws_client, UPDATE_SWITCH, switch_id=switch_id, settings={NAME: TAKEN_NAME})
    assert reply["result"]["problems"] == {NAME: "name_is_taken"}
    reply = await ask(hass, hass_ws_client, UPDATE_SWITCH, switch_id=switch_id, settings={TRACK_ENERGY: True})
    assert reply["result"]["problems"] == {POWER_SENSORS: "no_power_sensor_chosen"}
    assert settings_of(hass, switch_id)[NAME] == FOUNTAIN


async def test_page_says_who_is_in_the_way_of_a_plug(hass: HomeAssistant, hass_ws_client):
    """In service, this switch can't take a plug another in-service switch is using.
    The answer names that switch, so the page can offer to take it out of service."""
    await start_web_server(hass)
    await add_fake_plugs(hass, PLUG_A, PLUG_B)
    porch_id = await create_switch(hass, PORCH, [PLUG_A])
    switch_id = await create_switch(hass, FOUNTAIN, [PLUG_B])
    reply = await ask(hass, hass_ws_client, UPDATE_SWITCH, switch_id=switch_id, settings={PLUGS: [PLUG_B, PLUG_A]})
    assert reply["result"]["problems"] == {PLUGS: "plug_is_in_service_elsewhere"}
    assert reply["result"]["in_the_way"] == [
        {"id": porch_id, "name": PORCH, "in_service_entity_id": "switch.porch_lights_in_service"}
    ]


@pytest.mark.expect_in_log("not a valid option at 'settings.show_as'")
async def test_page_cannot_change_show_as(hass: HomeAssistant, hass_ws_client):
    """Show as decides the entity id, which must never change."""
    await start_web_server(hass)
    await add_fake_plugs(hass, PLUG_A)
    switch_id = await create_switch(hass, FOUNTAIN, [PLUG_A])
    reply = await ask(hass, hass_ws_client, UPDATE_SWITCH, switch_id=switch_id, settings={SHOW_AS: SHOW_AS_LIGHT})
    assert not reply["success"]



# ── The texts the page shares with Home Assistant's own forms ─────────────
ENGLISH = Path(__file__).resolve().parent.parent / "custom_components" / "roleplug" / "translations" / "en.json"
RUNNING_EXPLAINED = "step.power.data_description.track_running"


async def test_page_gets_the_same_explanations_as_the_forms(hass: HomeAssistant, hass_ws_client):
    await start_web_server(hass)
    await install_roleplug(hass)
    reply = await ask(hass, hass_ws_client, TEXTS, language="en")
    forms = json.loads(ENGLISH.read_text(encoding="utf-8"))["config_subentries"]["virtual_switch"]
    assert reply["result"]["texts"][RUNNING_EXPLAINED] == forms["step"]["power"]["data_description"]["track_running"]



# ── Deleting a switch from its page ───────────────────────────────────────
async def test_page_deletes_a_switch(hass: HomeAssistant, hass_ws_client):
    await start_web_server(hass)
    await add_fake_plugs(hass, PLUG_A)
    switch_id = await create_switch(hass, FOUNTAIN, [PLUG_A])
    reply = await ask(hass, hass_ws_client, DELETE_SWITCH, switch_id=switch_id)
    await hass.async_block_till_done()
    assert reply["result"] == {"deleted": True}
    assert switch_id not in roleplug_entry(hass).subentries
    assert hass.states.get(FOUNTAIN_SWITCH) is None


async def test_page_change_saves_the_icon(hass: HomeAssistant, hass_ws_client):
    await start_web_server(hass)
    await add_fake_plugs(hass, PLUG_A)
    switch_id = await create_switch(hass, FOUNTAIN, [PLUG_A])
    await ask(hass, hass_ws_client, UPDATE_SWITCH, switch_id=switch_id, settings={ICON: STRING_LIGHTS_ICON})
    await hass.async_block_till_done()
    assert settings_of(hass, switch_id)[ICON] == STRING_LIGHTS_ICON
    await ask(hass, hass_ws_client, UPDATE_SWITCH, switch_id=switch_id, settings={ICON: None})
    await hass.async_block_till_done()
    assert ICON not in settings_of(hass, switch_id)



# ── In service dates, from the page ─────────────────────────────────────
async def test_page_saves_in_service_by_date(hass: HomeAssistant, hass_ws_client):
    await start_web_server(hass)
    await add_fake_plugs(hass, PLUG_A)
    switch_id = await create_switch(hass, FOUNTAIN, [PLUG_A])
    dates = {IN_SERVICE_FROM: "06-01", IN_SERVICE_UNTIL: "08-31"}
    reply = await ask(hass, hass_ws_client, UPDATE_SWITCH, switch_id=switch_id, settings=dates)
    await hass.async_block_till_done()
    assert reply["result"] == {"saved": True}
    details = (await ask(hass, hass_ws_client, SWITCH_DETAILS, switch_id=switch_id))["result"]
    assert details["settings"][IN_SERVICE_FROM] == "06-01"
    reply = await ask(hass, hass_ws_client, UPDATE_SWITCH, switch_id=switch_id, settings={IN_SERVICE_FROM: "02-30"})
    assert reply["result"]["problems"] == {IN_SERVICE_FROM: "season_date_not_a_day"}
