"""End-to-end tests for a virtual switch whose entity ids change while it's running, by hand or
from RolePlug's page. Nothing about the switch itself may change."""

import asyncio

import pytest
from homeassistant.const import MAX_LENGTH_STATE_ENTITY_ID, STATE_OFF, STATE_ON
from homeassistant.core import HomeAssistant
from homeassistant.helpers import area_registry, entity_registry

from custom_components.roleplug.panel_api import (
    CHANGE_ENTITY_IDS,
    ENTITY_ID_CHANGES,
    UPDATE_SWITCH,
)
from custom_components.roleplug.settings_keys import (
    AREA,
    NAME,
    POWER_SENSORS,
    SCHEDULE_SWITCH,
    TRACK_ENERGY,
    TRACK_RUNNING,
    VIRTUAL_SWITCHES,
)

from .fake_plugs import PLUG_A, POWER_SENSOR, TURN_OFF, TURN_ON, add_fake_plugs
from .roleplug_setup import create_switch, roleplug_entry
from .test_panel import ask, start_web_server

PUMP = "Pump"
PUMP_IN_SERVICE = "switch.pump_in_service"
NEW_IN_SERVICE = "switch.fountain_in_service"
FOUNTAIN = "Fountain"
GARDEN = "Garden"
EVERYTHING_ON = {SCHEDULE_SWITCH: True, TRACK_RUNNING: True, TRACK_ENERGY: True, POWER_SENSORS: [POWER_SENSOR]}
EVERY_CHANGE = {
    "binary_sensor.pump_plug_offline": "binary_sensor.fountain_plug_offline",
    "switch.pump": "switch.fountain",
    "switch.pump_in_service": "switch.fountain_in_service",
    "switch.pump_automatic_schedule": "switch.fountain_automatic_schedule",
    "binary_sensor.pump_running": "binary_sensor.fountain_running",
    "sensor.pump_power": "sensor.fountain_power",
    "sensor.pump_energy": "sensor.fountain_energy",
}
SAVED_KILOWATT_HOURS = 12.5
LONG_ENOUGH_TO_ANSWER = 0.3


async def changes_offered(hass: HomeAssistant, hass_ws_client, switch_id: str) -> dict[str, str]:
    reply = (await ask(hass, hass_ws_client, ENTITY_ID_CHANGES, switch_id=switch_id))["result"]
    wanted = {each["now"]: f"{each['now'].split('.')[0]}.{reply['suggested']}{each['ending']}" for each in reply["entities"]}
    return {now: matching for now, matching in wanted.items() if now != matching}


async def change_to(hass: HomeAssistant, hass_ws_client, switch_id: str, chosen: str) -> dict[str, str]:
    reply = (await ask(hass, hass_ws_client, CHANGE_ENTITY_IDS, switch_id=switch_id, chosen=chosen))["result"]
    await hass.async_block_till_done()
    return reply


async def rename_pump(hass: HomeAssistant, hass_ws_client, **settings) -> str:
    """To Fountain. Doesn't wait for RolePlug's restart: the page doesn't either."""
    await start_web_server(hass)
    await add_fake_plugs(hass, PLUG_A)
    switch_id = await create_switch(hass, PUMP, [PLUG_A], **settings)
    assert (await ask(hass, hass_ws_client, UPDATE_SWITCH, switch_id=switch_id, settings={NAME: FOUNTAIN}))["result"] == {"saved": True}
    return switch_id


@pytest.mark.parametrize("in_service", [STATE_ON, STATE_OFF])
async def test_in_service_stays_as_it_is_under_a_new_entity_id(hass: HomeAssistant, in_service):
    await add_fake_plugs(hass, PLUG_A)
    await create_switch(hass, PUMP, [PLUG_A])
    if in_service == STATE_OFF:
        await hass.services.async_call("switch", TURN_OFF, {"entity_id": PUMP_IN_SERVICE}, blocking=True)
    entity_registry.async_get(hass).async_update_entity(PUMP_IN_SERVICE, new_entity_id=NEW_IN_SERVICE)
    await hass.async_block_till_done()
    assert hass.states.get(NEW_IN_SERVICE).state == in_service
    await hass.config_entries.async_reload(roleplug_entry(hass).entry_id)
    await hass.async_block_till_done()
    assert hass.states.get(NEW_IN_SERVICE).state == in_service


async def test_after_a_rename_every_entity_id_is_offered_to_match(hass: HomeAssistant, hass_ws_client):
    switch_id = await rename_pump(hass, hass_ws_client, **EVERYTHING_ON)
    assert await changes_offered(hass, hass_ws_client, switch_id) == EVERY_CHANGE
    assert hass.states.get("switch.pump")  # only offered


async def test_nothing_is_offered_right_after_adding_a_switch_in_an_area(hass: HomeAssistant, hass_ws_client):
    await start_web_server(hass)
    await add_fake_plugs(hass, PLUG_A)
    backyard = area_registry.async_get(hass).async_create("Backyard")
    switch_id = await create_switch(hass, PUMP, [PLUG_A], **EVERYTHING_ON, **{AREA: backyard.id})
    assert await changes_offered(hass, hass_ws_client, switch_id) == {}


async def test_an_entity_id_that_is_taken_gets_a_number(hass: HomeAssistant, hass_ws_client):
    hass.states.async_set("switch.fountain", STATE_ON)
    switch_id = await rename_pump(hass, hass_ws_client)
    assert (await changes_offered(hass, hass_ws_client, switch_id))["switch.pump"] == "switch.fountain_2"


async def test_changing_them_keeps_everything_as_it_was(hass: HomeAssistant, hass_ws_client):
    switch_id = await rename_pump(hass, hass_ws_client, **EVERYTHING_ON)
    await hass.async_block_till_done()
    for off in ("switch.pump_in_service", "switch.pump_automatic_schedule"):
        await hass.services.async_call("switch", TURN_OFF, {"entity_id": off}, blocking=True)
    fountain = roleplug_entry(hass).runtime_data[switch_id]
    fountain.energy.restore(SAVED_KILOWATT_HOURS)
    fountain.refresh_entities()

    assert await change_to(hass, hass_ws_client, switch_id, "fountain") == {"saved": True}
    for restarted in (False, True):
        if restarted:
            await hass.config_entries.async_reload(roleplug_entry(hass).entry_id)
            await hass.async_block_till_done()
        assert not [old for old in EVERY_CHANGE if hass.states.get(old)]
        assert hass.states.get("switch.fountain_in_service").state == STATE_OFF
        assert hass.states.get("switch.fountain_automatic_schedule").state == STATE_OFF
        assert float(hass.states.get("sensor.fountain_energy").state) == SAVED_KILOWATT_HOURS
    assert await changes_offered(hass, hass_ws_client, switch_id) == {}


async def test_a_switch_it_is_assigned_to_still_turns_it_on_and_off(hass: HomeAssistant, hass_ws_client):
    switch_id = await rename_pump(hass, hass_ws_client)
    await create_switch(hass, GARDEN, [], **{VIRTUAL_SWITCHES: [switch_id]})
    await change_to(hass, hass_ws_client, switch_id, "fountain")
    for service, state in ((TURN_ON, STATE_ON), (TURN_OFF, STATE_OFF)):
        await hass.services.async_call("switch", service, {"entity_id": "switch.garden"}, blocking=True)
        await hass.async_block_till_done()
        assert hass.states.get("switch.fountain").state == hass.states.get("switch.garden").state == state


@pytest.mark.parametrize("typed", ["", "back pump", "Pump", "_pump", "pump_", "back__pump", "switch.pump", "bombé"])
async def test_an_entity_id_home_assistant_would_not_accept_is_refused(hass: HomeAssistant, hass_ws_client, typed):
    switch_id = await rename_pump(hass, hass_ws_client)
    assert (await change_to(hass, hass_ws_client, switch_id, typed))["problem"] == "not_valid"
    assert hass.states.get("switch.pump")


async def test_an_entity_id_that_is_too_long_says_so(hass: HomeAssistant, hass_ws_client):
    switch_id = await rename_pump(hass, hass_ws_client)
    assert (await change_to(hass, hass_ws_client, switch_id, "x" * MAX_LENGTH_STATE_ENTITY_ID))["problem"] == "too_long"
    assert hass.states.get("switch.pump")


async def test_a_deleted_switch_is_not_said_to_be_changed(hass: HomeAssistant, hass_ws_client):
    await rename_pump(hass, hass_ws_client)
    reply = await ask(hass, hass_ws_client, CHANGE_ENTITY_IDS, switch_id="gone", chosen="fountain")
    assert reply["error"]["code"] == "not_found"


async def test_when_one_of_them_is_taken_none_are_changed(hass: HomeAssistant, hass_ws_client):
    hass.states.async_set("sensor.back_pump_energy", "1")
    switch_id = await rename_pump(hass, hass_ws_client, **EVERYTHING_ON)
    reply = await change_to(hass, hass_ws_client, switch_id, "back_pump")
    assert reply == {"problem": "taken", "entity_id": "sensor.back_pump_energy"}
    assert all(hass.states.get(entity_id) for entity_id in EVERY_CHANGE)


@pytest.mark.parametrize("command", [{"command": ENTITY_ID_CHANGES}, {"command": CHANGE_ENTITY_IDS, "chosen": "fountain"}])
async def test_entity_ids_wait_until_roleplug_has_restarted(hass: HomeAssistant, hass_ws_client, command):
    """The page asks right after saving, while the switches are still starting again."""
    await start_web_server(hass)
    await add_fake_plugs(hass, PLUG_A)
    switch_id = await create_switch(hass, PUMP, [PLUG_A])
    async with roleplug_entry(hass).setup_lock:  # what Home Assistant holds during a restart
        reply = asyncio.create_task(ask(hass, hass_ws_client, switch_id=switch_id, **command))
        _, still_waiting = await asyncio.wait({reply}, timeout=LONG_ENOUGH_TO_ANSWER)
        assert still_waiting
    assert (await reply)["success"]
