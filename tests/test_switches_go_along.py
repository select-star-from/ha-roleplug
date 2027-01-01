"""End to end: what's done to a virtual switch happens to the virtual switches in it too.

In service and Automatic schedule work like the light switch for a room. Nothing is remembered:
each switch can still be changed on its own, and the last change wins.
"""

from datetime import datetime

import pytest
from homeassistant.const import STATE_OFF, STATE_ON
from homeassistant.core import HomeAssistant, State
from homeassistant.exceptions import ServiceValidationError
from pytest_homeassistant.common import mock_restore_cache

from custom_components.roleplug.panel_api import LIST_SWITCHES, SWITCH_DETAILS
from custom_components.roleplug.settings_keys import (
    IN_SERVICE_FROM,
    IN_SERVICE_UNTIL,
    PLUGS,
    SCHEDULE_SWITCH,
    VIRTUAL_SWITCHES,
)

from .fake_plugs import PLUG_A, PLUG_B, PLUG_C, TURN_OFF, TURN_ON, add_fake_plugs
from .roleplug_setup import (
    change_switch,
    create_switch,
    roleplug_entry,
    running_switch,
)
from .test_groups_as_plugs import GROUP, add_group, press, state_of
from .test_panel import ask, start_web_server

CHRISTMAS, TREE, PORCH, LAMP, VALENTINES = "Christmas", "Tree", "Porch", "Lamp", "Valentines"
OTHER_PLUG = "switch.other_plug"
WITH_SCHEDULE = {SCHEDULE_SWITCH: True}
IN, OUT = STATE_ON, STATE_OFF
EVERYONE = ("christmas", "tree", "porch", "lamp")


async def christmas_with_three(hass: HomeAssistant, own_plugs: tuple[str, ...] = (), **settings) -> dict[str, str]:
    """Tree and Porch have an Automatic schedule. Lamp doesn't. Returns ids by name."""
    await add_fake_plugs(hass, PLUG_A, PLUG_B, PLUG_C, OTHER_PLUG)
    ids = {TREE: await create_switch(hass, TREE, [PLUG_A], **WITH_SCHEDULE)}
    ids[PORCH] = await create_switch(hass, PORCH, [PLUG_B], **WITH_SCHEDULE)
    ids[LAMP] = await create_switch(hass, LAMP, [PLUG_C])
    ids[CHRISTMAS] = await create_switch(
        hass, CHRISTMAS, list(own_plugs), **{VIRTUAL_SWITCHES: list(ids.values()), **WITH_SCHEDULE, **settings}
    )
    return ids


def service_of(name: str) -> str:
    return f"switch.{name}_in_service"


def schedule_of(name: str) -> str:
    return f"switch.{name}_automatic_schedule"


def in_service(hass: HomeAssistant) -> list[str]:
    """Christmas, Tree, Porch, Lamp."""
    return [state_of(hass, service_of(each)) for each in EVERYONE]


def schedules(hass: HomeAssistant) -> list[str]:
    """Christmas, Tree, Porch."""
    return [state_of(hass, schedule_of(each)) for each in EVERYONE[:3]]


async def restart(hass: HomeAssistant) -> None:
    assert await hass.config_entries.async_reload(roleplug_entry(hass).entry_id)
    await hass.async_block_till_done()


# ── In service ────────────────────────────────────────────────────────────
async def test_everything_in_it_goes_out_of_service_with_it_and_back(hass: HomeAssistant):
    await christmas_with_three(hass)
    await press(hass, TURN_OFF, service_of("christmas"))
    assert in_service(hass) == [OUT] * 4
    await press(hass, TURN_ON, service_of("christmas"))
    assert in_service(hass) == [IN] * 4


async def test_one_put_away_in_january_comes_back_with_the_rest(hass: HomeAssistant):
    """Nobody remembers in December what they did to just the tree."""
    await christmas_with_three(hass)
    await press(hass, TURN_OFF, service_of("tree"))
    assert in_service(hass) == [IN, OUT, IN, IN]
    await press(hass, TURN_OFF, service_of("christmas"))
    await press(hass, TURN_ON, service_of("christmas"))
    assert in_service(hass) == [IN] * 4


async def test_just_the_tree_can_be_in_service_for_a_party(hass: HomeAssistant):
    await christmas_with_three(hass)
    await press(hass, TURN_OFF, service_of("christmas"))
    await press(hass, TURN_ON, service_of("tree"))
    assert in_service(hass) == [OUT, IN, OUT, OUT]


async def test_putting_the_rest_in_service_is_turning_it_on_again(hass: HomeAssistant):
    await christmas_with_three(hass)
    await press(hass, TURN_OFF, service_of("tree"))
    await press(hass, TURN_ON, service_of("christmas"))
    assert in_service(hass) == [IN] * 4


async def test_one_whose_plug_is_in_service_elsewhere_stays_out(hass: HomeAssistant):
    await christmas_with_three(hass)
    await press(hass, TURN_OFF, service_of("christmas"))
    await create_switch(hass, VALENTINES, [PLUG_A])
    await press(hass, TURN_ON, service_of("christmas"))
    assert in_service(hass) == [IN, OUT, IN, IN]
    assert state_of(hass, service_of("valentines")) == IN
    await press(hass, TURN_OFF, service_of("valentines"))
    await press(hass, TURN_ON, service_of("christmas"))
    assert in_service(hass) == [IN] * 4


async def test_refused_itself_nothing_in_it_changes(hass: HomeAssistant):
    await christmas_with_three(hass, own_plugs=(OTHER_PLUG,))
    await press(hass, TURN_OFF, service_of("christmas"))
    await create_switch(hass, VALENTINES, [OTHER_PLUG])
    with pytest.raises(ServiceValidationError):
        await press(hass, TURN_ON, service_of("christmas"))
    assert in_service(hass) == [OUT] * 4


async def test_stepping_aside_takes_everything_in_it_along(hass: HomeAssistant):
    await christmas_with_three(hass, own_plugs=(OTHER_PLUG,))
    await create_switch(hass, VALENTINES, [OTHER_PLUG])
    await hass.services.async_call(
        "roleplug", "put_in_service", {"entity_id": service_of("valentines")}, blocking=True
    )
    assert in_service(hass) == [OUT] * 4
    assert state_of(hass, service_of("valentines")) == IN


async def test_it_reaches_every_depth_and_through_home_assistant_groups(hass: HomeAssistant):
    ids = await christmas_with_three(hass)
    await add_group(hass, GROUP, ["switch.porch"])
    await change_switch(hass, ids[TREE], **{VIRTUAL_SWITCHES: [ids[LAMP]]})
    await change_switch(hass, ids[CHRISTMAS], **{PLUGS: [GROUP], VIRTUAL_SWITCHES: [ids[TREE]]})
    await press(hass, TURN_OFF, service_of("christmas"))
    assert in_service(hass) == [OUT] * 4


async def test_switches_that_contain_each_other_do_no_harm(hass: HomeAssistant):
    ids = await christmas_with_three(hass)
    await change_switch(hass, ids[TREE], **{VIRTUAL_SWITCHES: [ids[CHRISTMAS]]})
    for service, state in ((TURN_OFF, OUT), (TURN_ON, IN)):
        await press(hass, service, service_of("tree"))
        assert in_service(hass) == [state] * 4
        await press(hass, service, schedule_of("tree"))
        assert schedules(hass) == [state] * 3


async def test_a_restart_leaves_each_as_it_was(hass: HomeAssistant):
    await christmas_with_three(hass)
    await press(hass, TURN_OFF, service_of("christmas"))
    await press(hass, TURN_ON, service_of("tree"))
    await press(hass, TURN_OFF, schedule_of("christmas"))
    await press(hass, TURN_ON, schedule_of("porch"))
    await restart(hass)
    assert in_service(hass) == [OUT, IN, OUT, OUT]
    assert schedules(hass) == [OUT, OUT, IN]


# ── Dates ─────────────────────────────────────────────────────────────────
async def test_dates_take_everything_in_it_along(hass: HomeAssistant, freezer):
    freezer.move_to(datetime(2026, 11, 20, 12))
    await christmas_with_three(hass, **{IN_SERVICE_FROM: "12-01", IN_SERVICE_UNTIL: "01-06"})
    assert in_service(hass) == [OUT] * 4
    freezer.move_to(datetime(2026, 12, 1, 12))
    await restart(hass)
    assert in_service(hass) == [IN] * 4
    freezer.move_to(datetime(2027, 1, 7, 12))
    await restart(hass)
    assert in_service(hass) == [OUT] * 4


async def test_catching_up_on_dates_goes_in_the_order_of_the_days(hass: HomeAssistant, freezer):
    """Home Assistant was off for a week: Christmas came in on the 1st, then the tree went out on the 4th."""
    freezer.move_to(datetime(2026, 11, 20, 12))
    ids = await christmas_with_three(hass, **{IN_SERVICE_FROM: "12-01", IN_SERVICE_UNTIL: "01-06"})
    await change_switch(hass, ids[TREE], **{IN_SERVICE_UNTIL: "12-03"})
    freezer.move_to(datetime(2026, 12, 8, 12))
    await restart(hass)
    assert in_service(hass) == [IN, OUT, IN, IN]


# ── Automatic schedule ────────────────────────────────────────────────────
async def test_pausing_it_pauses_everything_in_it_and_back(hass: HomeAssistant):
    await christmas_with_three(hass)
    await press(hass, TURN_OFF, schedule_of("christmas"))
    assert schedules(hass) == [STATE_OFF] * 3
    await press(hass, TURN_ON, "switch.christmas")  # still works by hand
    assert state_of(hass, "switch.tree") == STATE_ON
    await press(hass, TURN_ON, schedule_of("christmas"))
    assert schedules(hass) == [STATE_ON] * 3


async def test_the_last_change_to_a_schedule_wins(hass: HomeAssistant):
    await christmas_with_three(hass)
    await press(hass, TURN_OFF, schedule_of("christmas"))
    await press(hass, TURN_ON, schedule_of("tree"))
    assert schedules(hass) == [STATE_OFF, STATE_ON, STATE_OFF]
    await press(hass, TURN_OFF, schedule_of("christmas"))
    assert schedules(hass) == [STATE_OFF] * 3


async def test_one_without_a_schedule_isnt_paused_unseen(hass: HomeAssistant):
    ids = await christmas_with_three(hass)
    await press(hass, TURN_OFF, schedule_of("christmas"))
    assert running_switch(hass, ids[LAMP]).automatic_schedule_on  # before the change below, which starts every switch again
    await change_switch(hass, ids[LAMP], **WITH_SCHEDULE)
    assert state_of(hass, schedule_of("lamp")) == STATE_ON


async def test_a_schedule_paused_before_the_update_stays_paused(hass: HomeAssistant, hass_storage):
    """0.5.0 kept its answers in a file, which is cleaned up."""
    hass_storage["roleplug.schedules"] = {"version": 1, "minor_version": 1, "key": "roleplug.schedules", "data": {}}
    mock_restore_cache(hass, [State(schedule_of("tree"), STATE_OFF)])
    await add_fake_plugs(hass, PLUG_A)
    await create_switch(hass, TREE, [PLUG_A], **WITH_SCHEDULE)
    assert state_of(hass, schedule_of("tree")) == STATE_OFF
    assert "roleplug.schedules" not in hass_storage


# ── What the page gets ────────────────────────────────────────────────────
async def test_the_page_learns_who_goes_along_and_who_is_in_their_way(hass: HomeAssistant, hass_ws_client):
    await start_web_server(hass)
    ids = await christmas_with_three(hass)
    await create_switch(hass, VALENTINES, [PLUG_A])
    details = (await ask(hass, hass_ws_client, SWITCH_DETAILS, switch_id=ids[CHRISTMAS]))["result"]
    tree, porch, lamp = details["switches_inside"]
    assert [tree["name"], porch["name"], lamp["name"]] == [TREE, PORCH, LAMP]
    assert [other["name"] for other in tree["shared_with"]] == [VALENTINES]
    assert porch["shared_with"] == []
    assert tree["schedule_entity_id"] == schedule_of("tree")
    assert lamp["schedule_entity_id"] is None


async def test_the_list_knows_which_switches_are_in_each(hass: HomeAssistant, hass_ws_client):
    await start_web_server(hass)
    await christmas_with_three(hass)
    found = (await ask(hass, hass_ws_client, LIST_SWITCHES))["result"]["switches"]
    inside = {each["name"]: each["in_service_entity_ids_inside"] for each in found}
    assert inside[CHRISTMAS] == [service_of("tree"), service_of("porch"), service_of("lamp")]
    assert inside[TREE] == []
