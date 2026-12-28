"""End-to-end tests for pausing a group: the Automatic schedule of a virtual switch with switches in it."""

from homeassistant.const import STATE_OFF, STATE_ON
from homeassistant.core import HomeAssistant, State
from pytest_homeassistant_custom_component.common import mock_restore_cache

from custom_components.roleplug.panel_api import PAUSE, PAUSE_QUESTION
from custom_components.roleplug.settings_keys import (
    PLUGS,
    SCHEDULE_SWITCH,
    VIRTUAL_SWITCHES,
)

from .fake_plugs import PLUG_A, PLUG_B, PLUG_C, TURN_OFF, TURN_ON, add_fake_plugs
from .roleplug_setup import change_switch, create_switch, remove_switch, roleplug_entry
from .test_groups_as_plugs import GROUP, add_group, change_group, press, state_of
from .test_panel import ask, start_web_server

CHRISTMAS, TREE, PORCH, LAMP = "Christmas", "Tree", "Porch", "Lamp"
CHRISTMAS_SCHEDULE = "switch.christmas_automatic_schedule"
TREE_SCHEDULE = "switch.tree_automatic_schedule"
PORCH_SCHEDULE = "switch.porch_automatic_schedule"
ALL_THREE = (CHRISTMAS_SCHEDULE, TREE_SCHEDULE, PORCH_SCHEDULE)
WITH_SCHEDULE = {SCHEDULE_SWITCH: True}


async def christmas_with_schedules(hass: HomeAssistant) -> dict[str, str]:
    """Tree and Porch have an Automatic schedule. Lamp doesn't. Returns ids by name."""
    await add_fake_plugs(hass, PLUG_A, PLUG_B, PLUG_C)
    ids = {TREE: await create_switch(hass, TREE, [PLUG_A], **WITH_SCHEDULE)}
    ids[PORCH] = await create_switch(hass, PORCH, [PLUG_B], **WITH_SCHEDULE)
    ids[LAMP] = await create_switch(hass, LAMP, [PLUG_C])
    ids[CHRISTMAS] = await create_switch(hass, CHRISTMAS, [], **{VIRTUAL_SWITCHES: list(ids.values()), **WITH_SCHEDULE})
    return ids


def schedules(hass: HomeAssistant) -> list[str]:
    return [state_of(hass, entity_id) for entity_id in ALL_THREE]


def attribute(hass: HomeAssistant, entity_id: str, name: str):
    return hass.states.get(entity_id).attributes[name]


async def restart(hass: HomeAssistant) -> None:
    assert await hass.config_entries.async_reload(roleplug_entry(hass).entry_id)
    await hass.async_block_till_done()


async def test_pausing_the_group_pauses_its_switches_and_back(hass: HomeAssistant):
    await christmas_with_schedules(hass)
    await press(hass, TURN_OFF, CHRISTMAS_SCHEDULE)
    assert schedules(hass) == [STATE_OFF] * 3
    assert attribute(hass, TREE_SCHEDULE, "paused_by") == [CHRISTMAS]
    await press(hass, TURN_ON, CHRISTMAS_SCHEDULE)
    assert schedules(hass) == [STATE_ON] * 3
    assert attribute(hass, TREE_SCHEDULE, "paused_by") == []


async def test_a_paused_group_still_works_by_hand(hass: HomeAssistant):
    await christmas_with_schedules(hass)
    await press(hass, TURN_OFF, CHRISTMAS_SCHEDULE)
    await press(hass, TURN_ON, "switch.christmas")
    assert state_of(hass, "switch.tree") == STATE_ON


async def test_an_exception_shows_on_both(hass: HomeAssistant):
    await christmas_with_schedules(hass)
    await press(hass, TURN_OFF, CHRISTMAS_SCHEDULE)
    await press(hass, TURN_ON, TREE_SCHEDULE)
    assert schedules(hass) == [STATE_OFF, STATE_ON, STATE_OFF]
    assert attribute(hass, TREE_SCHEDULE, "running_although_paused") == [CHRISTMAS]
    assert attribute(hass, CHRISTMAS_SCHEDULE, "running_on_their_own") == [TREE]


async def test_a_restart_keeps_everything(hass: HomeAssistant):
    """Porch was paused itself, Tree is an exception: Home Assistant only saves on or off."""
    await christmas_with_schedules(hass)
    await press(hass, TURN_OFF, PORCH_SCHEDULE)
    await press(hass, TURN_OFF, CHRISTMAS_SCHEDULE)
    await press(hass, TURN_ON, TREE_SCHEDULE)
    await restart(hass)
    assert schedules(hass) == [STATE_OFF, STATE_ON, STATE_OFF]
    await press(hass, TURN_ON, CHRISTMAS_SCHEDULE)
    assert schedules(hass) == [STATE_ON, STATE_ON, STATE_OFF]


async def test_a_restart_while_paused_does_not_pause_the_switches_themselves(hass: HomeAssistant):
    await christmas_with_schedules(hass)
    await press(hass, TURN_OFF, CHRISTMAS_SCHEDULE)
    await restart(hass)
    await press(hass, TURN_ON, CHRISTMAS_SCHEDULE)
    assert schedules(hass) == [STATE_ON] * 3


async def test_what_is_remembered_is_on_disk(hass: HomeAssistant, hass_storage):
    ids = await christmas_with_schedules(hass)
    await press(hass, TURN_OFF, CHRISTMAS_SCHEDULE)
    saved = hass_storage["roleplug.schedules"]["data"]
    assert saved[ids[CHRISTMAS]]["on_itself"] is False
    assert saved[ids[TREE]]["on_itself"] is True


async def test_a_schedule_paused_before_the_update_stays_paused(hass: HomeAssistant):
    mock_restore_cache(hass, [State(TREE_SCHEDULE, STATE_OFF)])
    await add_fake_plugs(hass, PLUG_A)
    await create_switch(hass, TREE, [PLUG_A], **WITH_SCHEDULE)
    assert state_of(hass, TREE_SCHEDULE) == STATE_OFF


async def test_taking_a_switch_out_of_the_group_unpauses_it(hass: HomeAssistant):
    ids = await christmas_with_schedules(hass)
    await press(hass, TURN_OFF, CHRISTMAS_SCHEDULE)
    await change_switch(hass, ids[CHRISTMAS], **{VIRTUAL_SWITCHES: [ids[PORCH]]})
    assert schedules(hass) == [STATE_OFF, STATE_ON, STATE_OFF]


async def test_deleting_a_paused_group_unpauses_its_switches(hass: HomeAssistant):
    ids = await christmas_with_schedules(hass)
    await press(hass, TURN_OFF, CHRISTMAS_SCHEDULE)
    await remove_switch(hass, ids[CHRISTMAS])
    assert state_of(hass, TREE_SCHEDULE) == STATE_ON


async def test_removing_the_groups_schedule_switch_unpauses_its_switches(hass: HomeAssistant):
    ids = await christmas_with_schedules(hass)
    await press(hass, TURN_OFF, CHRISTMAS_SCHEDULE)
    await change_switch(hass, ids[CHRISTMAS], **{SCHEDULE_SWITCH: False})
    assert state_of(hass, TREE_SCHEDULE) == STATE_ON
    await change_switch(hass, ids[CHRISTMAS], **WITH_SCHEDULE)
    assert schedules(hass) == [STATE_ON] * 3


async def test_a_switch_in_a_home_assistant_group_is_paused_too(hass: HomeAssistant):
    ids = await christmas_with_schedules(hass)
    group = await add_group(hass, GROUP, ["switch.tree"])
    await change_switch(hass, ids[CHRISTMAS], **{PLUGS: [GROUP], VIRTUAL_SWITCHES: []})
    await press(hass, TURN_OFF, CHRISTMAS_SCHEDULE)
    assert schedules(hass) == [STATE_OFF, STATE_OFF, STATE_ON]
    await change_group(hass, group, ["switch.porch"])
    assert schedules(hass) == [STATE_OFF, STATE_ON, STATE_OFF]


# ── What the page asks ────────────────────────────────────────────────────
async def test_page_asks_with_the_names_of_switches_that_can_pause(hass: HomeAssistant, hass_ws_client):
    await start_web_server(hass)
    ids = await christmas_with_schedules(hass)
    question = (await ask(hass, hass_ws_client, PAUSE_QUESTION, switch_id=ids[CHRISTMAS]))["result"]
    assert question == {"would_pause": [TREE, PORCH], "on_their_own": [], "cannot_pause": [LAMP],
                        "pause_switches": True, "pause_exceptions": True}


async def test_the_pages_answer_is_saved_and_used_by_automations(hass: HomeAssistant, hass_ws_client):
    await start_web_server(hass)
    ids = await christmas_with_schedules(hass)
    reply = await ask(hass, hass_ws_client, PAUSE, switch_id=ids[CHRISTMAS], pause_switches=False)
    assert reply["result"] == {"paused": True}
    assert schedules(hass) == [STATE_OFF, STATE_ON, STATE_ON]
    assert attribute(hass, CHRISTMAS_SCHEDULE, "pauses_its_switches") is False
    await press(hass, TURN_ON, CHRISTMAS_SCHEDULE)
    await restart(hass)
    await press(hass, TURN_OFF, CHRISTMAS_SCHEDULE)
    assert schedules(hass) == [STATE_OFF, STATE_ON, STATE_ON]
    question = (await ask(hass, hass_ws_client, PAUSE_QUESTION, switch_id=ids[CHRISTMAS]))["result"]
    assert question["pause_switches"] is False


async def test_the_answer_about_an_exception_is_saved_too(hass: HomeAssistant, hass_ws_client):
    await start_web_server(hass)
    ids = await christmas_with_schedules(hass)
    await press(hass, TURN_OFF, CHRISTMAS_SCHEDULE)
    await press(hass, TURN_ON, TREE_SCHEDULE)
    await press(hass, TURN_ON, CHRISTMAS_SCHEDULE)
    question = (await ask(hass, hass_ws_client, PAUSE_QUESTION, switch_id=ids[CHRISTMAS]))["result"]
    assert (question["would_pause"], question["on_their_own"]) == ([PORCH], [TREE])
    await ask(hass, hass_ws_client, PAUSE, switch_id=ids[CHRISTMAS], pause_switches=True, pause_exceptions=False)
    assert schedules(hass) == [STATE_OFF, STATE_ON, STATE_OFF]
    await press(hass, TURN_ON, CHRISTMAS_SCHEDULE)
    await press(hass, TURN_OFF, CHRISTMAS_SCHEDULE)
    assert schedules(hass) == [STATE_OFF, STATE_ON, STATE_OFF]


async def test_pausing_a_switch_that_was_deleted_says_so(hass: HomeAssistant, hass_ws_client):
    await start_web_server(hass)
    await christmas_with_schedules(hass)
    for command in ({"type_": PAUSE, "pause_switches": True}, {"type_": PAUSE_QUESTION}):
        reply = await ask(hass, hass_ws_client, command.pop("type_"), switch_id="gone", **command)
        assert reply["error"]["code"] == "not_found"
