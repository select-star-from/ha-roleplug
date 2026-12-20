"""Tests for the RolePlug page in Home Assistant's sidebar, and the data it reads.

The page itself is JavaScript (custom_components/roleplug/panel/). These tests check
what Home Assistant's side provides: the sidebar entry, the page's file, and the
"roleplug/switches" command the page asks for its list of virtual switches.
"""

from http import HTTPStatus

from homeassistant.components import frontend
from homeassistant.core import HomeAssistant
from homeassistant.helpers import area_registry, device_registry, entity_registry
from homeassistant.setup import async_setup_component

from custom_components.roleplug.panel import PANEL_FILE_URL, PANEL_URL_PATH
from custom_components.roleplug.panel_api import LIST_SWITCHES
from custom_components.roleplug.settings_keys import (
    AREA,
    DOMAIN,
    ICON,
    POWER_MONITORING,
    POWER_SENSOR,
    SHOW_AS,
    SHOW_AS_LIGHT,
)

from .fake_plugs import PLUG_A, PLUG_B, POWER_SENSOR as FAKE_POWER_SENSOR, add_fake_plugs
from .roleplug_setup import create_switch, install_roleplug, roleplug_entry

PORCH = "Porch Lights"
DEHUMIDIFIER = "Dehumidifier"
BACKYARD = "Backyard"
STRING_LIGHTS_ICON = "mdi:string-lights"
FIRST_MESSAGE_ID = 1


async def start_web_server(hass: HomeAssistant) -> None:
    """The page and its command need Home Assistant's web server, as in a real install."""
    assert await async_setup_component(hass, "http", {})
    assert await async_setup_component(hass, "websocket_api", {})


async def ask_for_switches(hass: HomeAssistant, hass_ws_client) -> list[dict]:
    client = await hass_ws_client(hass)
    await client.send_json({"id": FIRST_MESSAGE_ID, "type": LIST_SWITCHES})
    reply = await client.receive_json()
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
    assert await hass.config_entries.async_unload(entry.entry_id)
    assert not frontend.async_panel_exists(hass, PANEL_URL_PATH)


async def test_the_page_file_is_served(hass: HomeAssistant, hass_client):
    await start_web_server(hass)
    await install_roleplug(hass)
    client = await hass_client()
    response = await client.get(PANEL_FILE_URL)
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
        hass, DEHUMIDIFIER, [PLUG_A], **{POWER_MONITORING: True, POWER_SENSOR: FAKE_POWER_SENSOR}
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
    assert porch["power_monitoring"] is False
    assert switches[dehumidifier_id]["power_monitoring"] is True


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
