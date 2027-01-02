"""End-to-end tests for virtual switches assigned to a virtual switch: Christmas holds Tree and Porch Lights."""

import pytest
from homeassistant.const import STATE_OFF, STATE_ON, STATE_UNAVAILABLE
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType

from custom_components.roleplug.panel_api import (
    ADD_SWITCH,
    ASSIGN_CHOICES,
    DELETE_SWITCH,
    LIST_SWITCHES,
    SWITCH_DETAILS,
    UPDATE_SWITCH,
)
from custom_components.roleplug.real_plugs import leads_back_to
from custom_components.roleplug.settings_keys import (
    DOMAIN,
    PLUGS,
    SHOWS_ON_WHEN,
    SHOWS_ON_WHEN_ALL_PLUGS_ARE_ON,
    VIRTUAL_SWITCHES,
)

from .fake_plugs import PLUG_A, PLUG_B, PLUG_C, TURN_OFF, TURN_ON, add_fake_plugs
from .roleplug_setup import (
    MENU_CHOICE,
    answer,
    change_switch,
    create_switch,
    open_edit_setup,
    open_section,
    remove_switch,
    roleplug_entry,
    settings_of,
)
from .test_groups_as_plugs import GROUP, add_group, press, state_of
from .test_panel import NEW_FOUNTAIN, ask, start_web_server

CHRISTMAS, CHRISTMAS_SWITCH = "Christmas", "switch.christmas"
TREE, TREE_SWITCH, TREE_IN_SERVICE = "Tree", "switch.tree", "switch.tree_in_service"
PORCH, PORCH_SWITCH = "Porch", "switch.porch"
OUTDOOR, OUTDOOR_SWITCH = "Outdoor", "switch.outdoor"
CHRISTMAS_IN_SERVICE = "switch.christmas_in_service"


async def christmas_with_tree_and_porch(hass: HomeAssistant, **settings):
    """Returns (what the plugs were told, ids by name)."""
    switched = await add_fake_plugs(hass, PLUG_A, PLUG_B, PLUG_C)
    tree = await create_switch(hass, TREE, [PLUG_A])
    porch = await create_switch(hass, PORCH, [PLUG_B])
    christmas = await create_switch(hass, CHRISTMAS, [], **{VIRTUAL_SWITCHES: [tree, porch], **settings})
    return switched, {TREE: tree, PORCH: porch, CHRISTMAS: christmas}


# ── On and off ────────────────────────────────────────────────────────────
async def test_turning_it_on_and_off_switches_everything_in_it(hass: HomeAssistant):
    switched, _ = await christmas_with_tree_and_porch(hass)
    await press(hass, TURN_ON, CHRISTMAS_SWITCH)
    assert sorted(switched) == [(TURN_ON, PLUG_A), (TURN_ON, PLUG_B)]
    assert [state_of(hass, e) for e in (CHRISTMAS_SWITCH, TREE_SWITCH, PORCH_SWITCH)] == [STATE_ON] * 3
    await press(hass, TURN_OFF, CHRISTMAS_SWITCH)
    assert [state_of(hass, e) for e in (CHRISTMAS_SWITCH, TREE_SWITCH, PORCH_SWITCH)] == [STATE_OFF] * 3


async def test_a_change_at_a_plug_comes_back_up(hass: HomeAssistant):
    await christmas_with_tree_and_porch(hass)
    await press(hass, TURN_ON, PLUG_A)
    assert state_of(hass, TREE_SWITCH) == STATE_ON
    assert state_of(hass, CHRISTMAS_SWITCH) == STATE_ON
    assert state_of(hass, PORCH_SWITCH) == STATE_OFF


async def test_all_needs_every_plug_in_every_switch(hass: HomeAssistant):
    await christmas_with_tree_and_porch(hass, **{SHOWS_ON_WHEN: SHOWS_ON_WHEN_ALL_PLUGS_ARE_ON})
    await press(hass, TURN_ON, TREE_SWITCH)
    assert state_of(hass, CHRISTMAS_SWITCH) == STATE_OFF
    await press(hass, TURN_ON, PORCH_SWITCH)
    assert state_of(hass, CHRISTMAS_SWITCH) == STATE_ON


async def test_plugs_of_its_own_go_along(hass: HomeAssistant):
    switched, ids = await christmas_with_tree_and_porch(hass)
    await change_switch(hass, ids[CHRISTMAS], **{PLUGS: [PLUG_C]})
    await press(hass, TURN_ON, CHRISTMAS_SWITCH)
    assert sorted(switched) == [(TURN_ON, PLUG_A), (TURN_ON, PLUG_B), (TURN_ON, PLUG_C)]


async def test_groups_can_hold_groups_to_any_depth(hass: HomeAssistant):
    switched, ids = await christmas_with_tree_and_porch(hass)
    top = ids[CHRISTMAS]
    for level in range(4):
        top = await create_switch(hass, f"Level {level}", [], **{VIRTUAL_SWITCHES: [top, ids[TREE]]})
    await press(hass, TURN_ON, "switch.level_3")
    assert sorted(switched) == [(TURN_ON, PLUG_A), (TURN_ON, PLUG_B)]
    assert state_of(hass, "switch.level_3") == STATE_ON


# ── In service, until step 3 is built: each switch has its own ────────────
async def test_a_put_away_switch_is_skipped(hass: HomeAssistant):
    switched, _ = await christmas_with_tree_and_porch(hass)
    await press(hass, TURN_OFF, TREE_IN_SERVICE)
    await press(hass, TURN_ON, CHRISTMAS_SWITCH)
    assert switched == [(TURN_ON, PLUG_B)]
    assert state_of(hass, CHRISTMAS_SWITCH) == STATE_ON


async def test_everything_in_it_put_away_makes_it_unavailable(hass: HomeAssistant):
    await christmas_with_tree_and_porch(hass)
    await press(hass, TURN_OFF, TREE_IN_SERVICE)
    await press(hass, TURN_OFF, "switch.porch_in_service")
    assert state_of(hass, CHRISTMAS_SWITCH) == STATE_UNAVAILABLE
    await press(hass, TURN_ON, TREE_IN_SERVICE)
    assert state_of(hass, CHRISTMAS_SWITCH) == STATE_OFF


async def test_a_switch_put_back_on_its_own_works_while_the_group_is_away(hass: HomeAssistant):
    await christmas_with_tree_and_porch(hass)
    await press(hass, TURN_OFF, CHRISTMAS_IN_SERVICE)
    await press(hass, TURN_ON, TREE_IN_SERVICE)
    assert state_of(hass, CHRISTMAS_SWITCH) == STATE_UNAVAILABLE
    await press(hass, TURN_ON, TREE_SWITCH)
    assert state_of(hass, TREE_SWITCH) == STATE_ON


async def test_a_switch_in_two_groups_does_not_put_either_out_of_service(hass: HomeAssistant):
    _, ids = await christmas_with_tree_and_porch(hass)
    await create_switch(hass, OUTDOOR, [], **{VIRTUAL_SWITCHES: [ids[TREE], ids[PORCH]]})
    everyone = (CHRISTMAS_IN_SERVICE, TREE_IN_SERVICE, "switch.outdoor_in_service", "switch.porch_in_service")
    assert [state_of(hass, e) for e in everyone] == [STATE_ON] * 4
    assert await hass.config_entries.async_reload(roleplug_entry(hass).entry_id)
    await hass.async_block_till_done()
    assert [state_of(hass, e) for e in everyone] == [STATE_ON] * 4


async def test_an_unrelated_switch_on_the_same_plug_still_steps_aside(hass: HomeAssistant):
    switched, _ = await christmas_with_tree_and_porch(hass)
    await create_switch(hass, "Valentines", [PLUG_A])
    await hass.services.async_call(DOMAIN, "put_in_service", {"entity_id": "switch.valentines"}, blocking=True)
    await hass.async_block_till_done()
    assert state_of(hass, TREE_IN_SERVICE) == STATE_OFF
    assert state_of(hass, CHRISTMAS_IN_SERVICE) == STATE_ON
    await press(hass, TURN_ON, CHRISTMAS_SWITCH)
    assert switched == [(TURN_ON, PLUG_B)]


# ── Deleting ──────────────────────────────────────────────────────────────
async def test_deleting_a_switch_in_a_group_leaves_the_group_working(hass: HomeAssistant):
    switched, ids = await christmas_with_tree_and_porch(hass)
    await remove_switch(hass, ids[TREE])
    await press(hass, TURN_ON, CHRISTMAS_SWITCH)
    assert switched == [(TURN_ON, PLUG_B)]


async def test_deleting_the_group_leaves_its_switches(hass: HomeAssistant, hass_ws_client):
    await start_web_server(hass)
    _, ids = await christmas_with_tree_and_porch(hass)
    assert (await ask(hass, hass_ws_client, DELETE_SWITCH, switch_id=ids[CHRISTMAS]))["result"] == {"deleted": True}
    await hass.async_block_till_done()
    assert state_of(hass, TREE_SWITCH) == STATE_OFF


# ── What the page is told ─────────────────────────────────────────────────
async def test_page_lists_what_is_in_it_and_what_it_is_in(hass: HomeAssistant, hass_ws_client):
    await start_web_server(hass)
    _, ids = await christmas_with_tree_and_porch(hass)
    top = await create_switch(hass, OUTDOOR, [], **{VIRTUAL_SWITCHES: [ids[CHRISTMAS]]})
    christmas = (await ask(hass, hass_ws_client, SWITCH_DETAILS, switch_id=ids[CHRISTMAS]))["result"]
    assert [(inside["id"], inside["name"], inside["entity_id"]) for inside in christmas["virtual_switches"]] == [
        (ids[TREE], TREE, TREE_SWITCH), (ids[PORCH], PORCH, PORCH_SWITCH)]
    tree = (await ask(hass, hass_ws_client, SWITCH_DETAILS, switch_id=ids[TREE]))["result"]
    assert tree["groups_above"] == [[{"id": top, "name": OUTDOOR}, {"id": ids[CHRISTMAS], "name": CHRISTMAS}]]
    listed = (await ask(hass, hass_ws_client, LIST_SWITCHES))["result"]["switches"]
    assert {each["name"]: each["switch_count"] for each in listed} == {TREE: 0, PORCH: 0, CHRISTMAS: 2, OUTDOOR: 1}


async def test_choices_that_would_loop_say_so(hass: HomeAssistant, hass_ws_client):
    await start_web_server(hass)
    _, ids = await christmas_with_tree_and_porch(hass)
    choices = (await ask(hass, hass_ws_client, ASSIGN_CHOICES, switch_id=ids[TREE], plugs=[PLUG_A], virtual_switches=[]))["result"]
    assert {each["name"]: each["would_loop"] for each in choices["virtual_switches"]} == {PORCH: False, CHRISTMAS: True}


async def test_choices_that_repeat_a_plug_say_where_it_is(hass: HomeAssistant, hass_ws_client):
    await start_web_server(hass)
    _, ids = await christmas_with_tree_and_porch(hass)
    # Christmas is about to get Plug C and keep Tree: Plug A is already in Tree.
    choices = (await ask(hass, hass_ws_client, ASSIGN_CHOICES, switch_id=ids[CHRISTMAS], plugs=[PLUG_C], virtual_switches=[ids[TREE]]))["result"]
    assert choices["plugs_already_in"] == {PLUG_A: TREE}
    # A new switch with Plug A: Tree would bring it a second time.
    choices = (await ask(hass, hass_ws_client, ASSIGN_CHOICES, plugs=[PLUG_A], virtual_switches=[]))["result"]
    repeats = {each["name"]: each["repeats_plug"] for each in choices["virtual_switches"]}
    assert repeats[PORCH] is None
    assert repeats[TREE]["plug"] == PLUG_A
    assert repeats[TREE]["already_in"] is None  # the switch being added has no name to show yet
    assert repeats[CHRISTMAS]["plug"] == PLUG_A


async def test_a_plug_already_in_the_group_above_is_blocked_too(hass: HomeAssistant, hass_ws_client):
    await start_web_server(hass)
    _, ids = await christmas_with_tree_and_porch(hass)
    await change_switch(hass, ids[CHRISTMAS], **{PLUGS: [PLUG_C]})
    choices = (await ask(hass, hass_ws_client, ASSIGN_CHOICES, switch_id=ids[TREE], plugs=[PLUG_A], virtual_switches=[]))["result"]
    assert choices["plugs_already_in"] == {PLUG_C: CHRISTMAS}
    reply = (await ask(hass, hass_ws_client, UPDATE_SWITCH, switch_id=ids[TREE], settings={PLUGS: [PLUG_A, PLUG_C]}))["result"]
    assert reply["problems"] == {PLUGS: "plug_already_in_group"}


async def test_saving_checks_for_loops_again(hass: HomeAssistant, hass_ws_client):
    """Two tabs: each choice looked fine when it was drawn."""
    await start_web_server(hass)
    _, ids = await christmas_with_tree_and_porch(hass)
    reply = (await ask(hass, hass_ws_client, UPDATE_SWITCH, switch_id=ids[TREE], settings={VIRTUAL_SWITCHES: [ids[CHRISTMAS]]}))["result"]
    assert reply["problems"] == {VIRTUAL_SWITCHES: "switch_would_loop"}
    assert reply["words"] == {"other": CHRISTMAS, "name": TREE}
    assert not settings_of(hass, ids[TREE]).get(VIRTUAL_SWITCHES)


async def test_saving_checks_for_repeated_plugs_again(hass: HomeAssistant, hass_ws_client):
    await start_web_server(hass)
    _, ids = await christmas_with_tree_and_porch(hass)
    reply = (await ask(hass, hass_ws_client, UPDATE_SWITCH, switch_id=ids[CHRISTMAS], settings={PLUGS: [PLUG_B]}))["result"]
    assert reply["problems"] == {PLUGS: "plug_already_in_group"}
    assert reply["words"] == {"plug": PLUG_B, "other": PORCH, "name": CHRISTMAS}


async def test_a_new_switch_is_added_with_switches_in_it(hass: HomeAssistant, hass_ws_client):
    await start_web_server(hass)
    switched, ids = await christmas_with_tree_and_porch(hass)
    settings = {**NEW_FOUNTAIN, PLUGS: [], VIRTUAL_SWITCHES: [ids[PORCH], "deleted_meanwhile"]}
    reply = (await ask(hass, hass_ws_client, ADD_SWITCH, settings=settings))["result"]
    await hass.async_block_till_done()
    assert settings_of(hass, reply["switch_id"])[VIRTUAL_SWITCHES] == [ids[PORCH]]
    await press(hass, TURN_ON, "switch.garden_fountain")
    assert switched == [(TURN_ON, PLUG_B)]


async def test_a_new_switch_repeating_a_plug_is_refused(hass: HomeAssistant, hass_ws_client):
    await start_web_server(hass)
    _, ids = await christmas_with_tree_and_porch(hass)
    settings = {**NEW_FOUNTAIN, PLUGS: [PLUG_B], VIRTUAL_SWITCHES: [ids[PORCH]]}
    reply = (await ask(hass, hass_ws_client, ADD_SWITCH, settings=settings))["result"]
    assert reply["problems"] == {PLUGS: "plug_already_in_group"}


async def test_renaming_keeps_what_is_in_it(hass: HomeAssistant, hass_ws_client):
    await start_web_server(hass)
    _, ids = await christmas_with_tree_and_porch(hass)
    assert (await ask(hass, hass_ws_client, UPDATE_SWITCH, switch_id=ids[CHRISTMAS], settings={"name": "Xmas"}))["result"] == {"saved": True}
    await hass.async_block_till_done()
    assert settings_of(hass, ids[CHRISTMAS])[VIRTUAL_SWITCHES] == [ids[TREE], ids[PORCH]]


async def test_a_loop_through_a_home_assistant_group_does_no_harm(hass: HomeAssistant):
    switched, ids = await christmas_with_tree_and_porch(hass)
    await add_group(hass, GROUP, [PLUG_C, CHRISTMAS_SWITCH])
    await change_switch(hass, ids[TREE], **{PLUGS: [PLUG_A, GROUP]})
    await press(hass, TURN_ON, CHRISTMAS_SWITCH)
    assert sorted(switched) == [(TURN_ON, PLUG_A), (TURN_ON, PLUG_B), (TURN_ON, PLUG_C)]
    for plug in (PLUG_A, PLUG_B, PLUG_C):
        await press(hass, TURN_OFF, plug)
    assert state_of(hass, CHRISTMAS_SWITCH) == STATE_OFF


# ── Home Assistant's own forms ────────────────────────────────────────────
async def test_reconfigure_offers_only_switches_that_fit(hass: HomeAssistant):
    _, ids = await christmas_with_tree_and_porch(hass)
    result = await open_section(hass, ids[TREE], "virtual_switches")
    (options,) = [field.config["options"] for field in result["data_schema"].schema.values()]
    assert [option["label"] for option in options] == [PORCH]
    await answer(hass, result, {VIRTUAL_SWITCHES: [ids[PORCH]]})
    await hass.async_block_till_done()
    assert settings_of(hass, ids[TREE])[VIRTUAL_SWITCHES] == [ids[PORCH]]


async def test_reconfigure_refuses_a_plug_already_in_the_group(hass: HomeAssistant):
    _, ids = await christmas_with_tree_and_porch(hass)
    result = await open_edit_setup(hass, ids[CHRISTMAS])
    result = await answer(hass, result, {MENU_CHOICE: "plugs"})
    result = await answer(hass, result, {PLUGS: [PLUG_A], SHOWS_ON_WHEN: "any"})
    assert result["errors"] == {PLUGS: "plug_already_in_group"}
    result = await answer(hass, result, {PLUGS: [PLUG_C], SHOWS_ON_WHEN: "any"})
    await hass.async_block_till_done()
    assert result["type"] is FlowResultType.ABORT
    assert settings_of(hass, ids[CHRISTMAS])[PLUGS] == [PLUG_C]


async def test_reconfigure_refuses_a_loop_made_while_the_form_was_open(hass: HomeAssistant):
    """Porch was fine when the form opened. Then someone assigned Tree to it."""
    _, ids = await christmas_with_tree_and_porch(hass)
    result = await open_section(hass, ids[TREE], "virtual_switches")
    await change_switch(hass, ids[PORCH], **{VIRTUAL_SWITCHES: [ids[TREE]]})
    result = await answer(hass, result, {VIRTUAL_SWITCHES: [ids[PORCH]]})
    assert result["errors"] == {VIRTUAL_SWITCHES: "switch_would_loop"}
    result = await answer(hass, result, {VIRTUAL_SWITCHES: []})
    assert result["type"] is FlowResultType.ABORT
    assert not settings_of(hass, ids[TREE]).get(VIRTUAL_SWITCHES)


@pytest.mark.parametrize("settings", [{}, {VIRTUAL_SWITCHES: []}])
async def test_a_switch_saved_before_this_existed_still_works(hass: HomeAssistant, settings):
    switched = await add_fake_plugs(hass, PLUG_A)
    await create_switch(hass, TREE, [PLUG_A], **settings)
    await press(hass, TURN_ON, TREE_SWITCH)
    assert switched == [(TURN_ON, PLUG_A)]


async def test_a_loop_is_noticed_even_through_a_switch_that_is_put_away(hass: HomeAssistant):
    """It would start going round once that one is back in service."""
    _, ids = await christmas_with_tree_and_porch(hass)
    await add_group(hass, GROUP, [CHRISTMAS_SWITCH])
    await press(hass, TURN_OFF, CHRISTMAS_IN_SERVICE)
    assert leads_back_to(hass, ids[TREE], GROUP)
