"""Tests for saving a change to a switch: the page and the Edit setup form must do the same thing.

Every test here runs twice, once through each. Add one whenever saving gains a rule.
"""

import pytest
from homeassistant.const import STATE_ON
from homeassistant.core import HomeAssistant
from homeassistant.helpers import area_registry, device_registry

from custom_components.roleplug.device import current_area_of_device, find_device
from custom_components.roleplug.panel_api import SWITCH_DETAILS, UPDATE_SWITCH
from custom_components.roleplug.settings_keys import (
    AREA,
    NAME,
    PLUGS,
    SHOWS_ON_WHEN,
    SHOWS_ON_WHEN_ALL_PLUGS_ARE_ON,
    VIRTUAL_SWITCHES,
)

from .fake_plugs import PLUG_A, PLUG_B, PLUG_C, add_fake_plugs
from .roleplug_setup import (
    answer,
    create_switch,
    open_section,
    roleplug_entry,
    settings_of,
)
from .test_groups_as_plugs import (
    CHRISTMAS_IN_SERVICE,
    GROUP,
    VALENTINES_IN_SERVICE,
    add_group,
    change_group,
)
from .test_panel import ask, start_web_server

FOUNTAIN = "Fountain"
NEW_NAME = "Fountain Pump"
CHRISTMAS = "Christmas"
VALENTINES = "Valentines"
KITCHEN = "Kitchen"
BACKYARD = "Backyard"
NO_AREA = None
BASICS = "basics"
PLUGS_SECTION = "plugs"
DELETED_SWITCH = "deleted_since"


@pytest.fixture(params=["page", "form"])
def save(request, hass: HomeAssistant, hass_ws_client):
    """Save changes by one route or the other. Answers the problems by field; empty when saved."""

    async def by_page(switch_id: str, section: str, changes: dict) -> dict:
        reply = await ask(hass, hass_ws_client, UPDATE_SWITCH, switch_id=switch_id, settings=changes)
        await hass.async_block_till_done()
        return reply["result"].get("problems", {})

    async def by_form(switch_id: str, section: str, changes: dict) -> dict:
        shown = await open_section(hass, switch_id, section)
        filled_in = {field: value for field, value in changes.items() if value is not None}
        result = await answer(hass, shown, filled_in)
        await hass.async_block_till_done()
        return result.get("errors") or {}

    return by_page if request.param == "page" else by_form


@pytest.fixture
async def areas(hass: HomeAssistant) -> dict[str, str]:
    registry = area_registry.async_get(hass)
    return {name: registry.async_create(name).id for name in (KITCHEN, BACKYARD)}


async def fountain_in(hass: HomeAssistant, area_id: str) -> str:
    await start_web_server(hass)
    await add_fake_plugs(hass, PLUG_A)
    return await create_switch(hass, FOUNTAIN, [PLUG_A], **{AREA: area_id})


def area_of(hass: HomeAssistant, switch_id: str) -> str | None:
    return current_area_of_device(hass, roleplug_entry(hass).entry_id, switch_id)


async def test_a_new_area_moves_the_device(hass: HomeAssistant, save, areas):
    switch_id = await fountain_in(hass, areas[KITCHEN])
    assert await save(switch_id, BASICS, {NAME: FOUNTAIN, AREA: areas[BACKYARD]}) == {}
    assert settings_of(hass, switch_id)[AREA] == areas[BACKYARD]
    assert area_of(hass, switch_id) == areas[BACKYARD]


async def test_no_area_takes_the_device_out_of_its_area(hass: HomeAssistant, save, areas):
    switch_id = await fountain_in(hass, areas[KITCHEN])
    assert await save(switch_id, BASICS, {NAME: FOUNTAIN, AREA: NO_AREA}) == {}
    assert AREA not in settings_of(hass, switch_id)
    assert area_of(hass, switch_id) is None


async def test_a_name_with_spaces_around_it_is_saved_without_them(hass: HomeAssistant, save, areas):
    switch_id = await fountain_in(hass, areas[KITCHEN])
    assert await save(switch_id, BASICS, {NAME: f"  {NEW_NAME} ", AREA: areas[KITCHEN]}) == {}
    assert settings_of(hass, switch_id)[NAME] == NEW_NAME


async def test_a_clash_from_an_edited_group_does_not_block_other_changes(hass: HomeAssistant, save):
    """Editing the group caused the sharing. Only newly chosen plugs are checked, not the ones it has."""
    await start_web_server(hass)
    await add_fake_plugs(hass, PLUG_A, PLUG_B)
    group = await add_group(hass, GROUP, [PLUG_B])
    christmas = await create_switch(hass, CHRISTMAS, [GROUP])
    await create_switch(hass, VALENTINES, [PLUG_A])
    await change_group(hass, group, [PLUG_A, PLUG_B])
    changes = {PLUGS: [GROUP], SHOWS_ON_WHEN: SHOWS_ON_WHEN_ALL_PLUGS_ARE_ON}
    assert await save(christmas, PLUGS_SECTION, changes) == {}
    assert settings_of(hass, christmas)[SHOWS_ON_WHEN] == SHOWS_ON_WHEN_ALL_PLUGS_ARE_ON


async def test_a_clash_from_an_edited_group_does_not_block_removing_another_plug(hass: HomeAssistant, save):
    await start_web_server(hass)
    await add_fake_plugs(hass, PLUG_A, PLUG_B, PLUG_C)
    group = await add_group(hass, GROUP, [PLUG_B])
    christmas = await create_switch(hass, CHRISTMAS, [GROUP, PLUG_C])
    await create_switch(hass, VALENTINES, [PLUG_A])
    await change_group(hass, group, [PLUG_A, PLUG_B])
    changes = {PLUGS: [GROUP], SHOWS_ON_WHEN: SHOWS_ON_WHEN_ALL_PLUGS_ARE_ON}
    assert await save(christmas, PLUGS_SECTION, changes) == {}
    assert settings_of(hass, christmas)[PLUGS] == [GROUP]
    for in_service in (CHRISTMAS_IN_SERVICE, VALENTINES_IN_SERVICE):
        assert hass.states.get(in_service).state == STATE_ON  # nobody is taken out without asking


async def test_a_repeated_plug_from_before_does_not_block_removing_a_plug(hass: HomeAssistant, save):
    await start_web_server(hass)
    await add_fake_plugs(hass, PLUG_A, PLUG_B, PLUG_C)
    valentines = await create_switch(hass, VALENTINES, [PLUG_A])
    christmas = await create_switch(hass, CHRISTMAS, [PLUG_A, PLUG_B, PLUG_C], **{VIRTUAL_SWITCHES: [valentines]})
    changes = {PLUGS: [PLUG_A, PLUG_B], SHOWS_ON_WHEN: SHOWS_ON_WHEN_ALL_PLUGS_ARE_ON}
    assert await save(christmas, PLUGS_SECTION, changes) == {}
    assert settings_of(hass, christmas)[PLUGS] == [PLUG_A, PLUG_B]


async def test_a_newly_chosen_plug_that_clashes_is_refused(hass: HomeAssistant, save):
    await start_web_server(hass)
    await add_fake_plugs(hass, PLUG_A, PLUG_B)
    christmas = await create_switch(hass, CHRISTMAS, [PLUG_B])
    await create_switch(hass, VALENTINES, [PLUG_A])
    changes = {PLUGS: [PLUG_A, PLUG_B], SHOWS_ON_WHEN: SHOWS_ON_WHEN_ALL_PLUGS_ARE_ON}
    assert await save(christmas, PLUGS_SECTION, changes) == {PLUGS: "plug_is_in_service_elsewhere"}
    assert settings_of(hass, christmas)[PLUGS] == [PLUG_B]


async def test_a_plug_already_in_an_assigned_switch_is_refused(hass: HomeAssistant, save):
    await start_web_server(hass)
    await add_fake_plugs(hass, PLUG_A, PLUG_B)
    valentines = await create_switch(hass, VALENTINES, [PLUG_A])
    christmas = await create_switch(hass, CHRISTMAS, [PLUG_B], **{VIRTUAL_SWITCHES: [valentines]})
    changes = {PLUGS: [PLUG_A, PLUG_B], SHOWS_ON_WHEN: SHOWS_ON_WHEN_ALL_PLUGS_ARE_ON}
    assert await save(christmas, PLUGS_SECTION, changes) == {PLUGS: "plug_already_in_group"}


async def test_an_assigned_switch_deleted_since_does_not_block_a_new_name(hass: HomeAssistant, save):
    """Nothing about the plugs or switches is being changed, so a repeated plug from before is let be."""
    await start_web_server(hass)
    await add_fake_plugs(hass, PLUG_A)
    valentines = await create_switch(hass, VALENTINES, [PLUG_A])
    christmas = await create_switch(hass, CHRISTMAS, [PLUG_A], **{VIRTUAL_SWITCHES: [valentines, DELETED_SWITCH]})
    assert await save(christmas, BASICS, {NAME: NEW_NAME}) == {}
    assert settings_of(hass, christmas)[VIRTUAL_SWITCHES] == [valentines]


async def test_page_is_given_the_area_the_device_is_in_now(hass: HomeAssistant, hass_ws_client, areas):
    """The page sends every setting back when saving. Given the area chosen long ago, a new name
    would also undo a move made on the device page."""
    switch_id = await fountain_in(hass, areas[KITCHEN])
    device = find_device(hass, roleplug_entry(hass).entry_id, switch_id)
    device_registry.async_get(hass).async_update_device(device.id, area_id=areas[BACKYARD])
    details = (await ask(hass, hass_ws_client, SWITCH_DETAILS, switch_id=switch_id))["result"]
    assert details["settings"][AREA] == areas[BACKYARD]


async def test_saving_something_else_does_not_undo_a_move_on_the_device_page(hass: HomeAssistant, save, areas):
    switch_id = await fountain_in(hass, areas[KITCHEN])
    device = find_device(hass, roleplug_entry(hass).entry_id, switch_id)
    device_registry.async_get(hass).async_update_device(device.id, area_id=areas[BACKYARD])
    changes = {PLUGS: [PLUG_A], SHOWS_ON_WHEN: SHOWS_ON_WHEN_ALL_PLUGS_ARE_ON}
    assert await save(switch_id, PLUGS_SECTION, changes) == {}
    assert area_of(hass, switch_id) == areas[BACKYARD]
