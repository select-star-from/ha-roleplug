"""End-to-end tests for Home Assistant groups assigned as plugs.

RolePlug works out the real plugs behind a group and switches each one once, reads on or off from
them, and compares them when switches share plugs. Nothing a group contains can make it go round.
"""

import asyncio

import pytest
from homeassistant.const import STATE_OFF, STATE_ON, STATE_UNAVAILABLE
from homeassistant.core import HomeAssistant, State, callback
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers.event import async_track_state_change_event
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    mock_restore_cache,
)

from custom_components.roleplug.panel_api import (
    ADD_CHOICES,
    SWITCH_DETAILS,
    UPDATE_SWITCH,
)
from custom_components.roleplug.settings_keys import (
    DOMAIN,
    PLUGS,
    SHOWS_ON_WHEN,
    SHOWS_ON_WHEN_ALL_PLUGS_ARE_ON,
)

from .fake_plugs import (
    LIGHT_PLUG,
    PLUG_A,
    PLUG_B,
    PLUG_C,
    TURN_OFF,
    TURN_ON,
    add_fake_plugs,
    set_plug,
    unplug,
)
from .roleplug_setup import change_switch, create_switch, roleplug_entry
from .test_panel import ask, start_web_server

CHRISTMAS = "Christmas"
VALENTINES = "Valentines"
CHRISTMAS_SWITCH = "switch.christmas"
VALENTINES_SWITCH = "switch.valentines"
CHRISTMAS_IN_SERVICE = "switch.christmas_in_service"
VALENTINES_IN_SERVICE = "switch.valentines_in_service"
GROUP = "switch.backyard"
OTHER_GROUP = "switch.front"
ZIGBEE_GROUP = "switch.zigbee_group"
HELPER = "group"
TOO_LONG_SECONDS = 5


async def add_group(hass: HomeAssistant, entity_id: str, members: list[str], **options) -> MockConfigEntry:
    """A group made in Settings -> Helpers."""
    name = entity_id.split(".", 1)[1].capitalize()
    entry = MockConfigEntry(domain=HELPER, title=name, data={}, options={
        "group_type": "switch", "name": name, "entities": members, "hide_members": False, "all": False, **options})
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert hass.states.get(entity_id) is not None
    return entry


async def change_group(hass: HomeAssistant, group: MockConfigEntry, members: list[str]) -> None:
    """Someone edits the group in Home Assistant, without RolePlug."""
    hass.config_entries.async_update_entry(group, options={**group.options, "entities": members})
    await hass.async_block_till_done()
    await hass.config_entries.async_reload(group.entry_id)
    await hass.async_block_till_done()


async def press(hass: HomeAssistant, service: str, entity_id: str) -> None:
    async with asyncio.timeout(TOO_LONG_SECONDS):
        await hass.services.async_call("switch", service, {"entity_id": entity_id}, blocking=True)
    await hass.async_block_till_done()


def state_of(hass: HomeAssistant, entity_id: str) -> str:
    return hass.states.get(entity_id).state


# ── Switching and state ───────────────────────────────────────────────────
async def test_each_real_plug_is_switched_once(hass: HomeAssistant):
    """Assigned directly and in two groups: still one command."""
    switched = await add_fake_plugs(hass, PLUG_A, PLUG_B)
    await add_group(hass, GROUP, [PLUG_A, PLUG_B])
    await add_group(hass, OTHER_GROUP, [GROUP, PLUG_B])
    await create_switch(hass, CHRISTMAS, [PLUG_A, GROUP, OTHER_GROUP])
    await press(hass, TURN_ON, CHRISTMAS_SWITCH)
    assert sorted(switched) == [(TURN_ON, PLUG_A), (TURN_ON, PLUG_B)]
    assert state_of(hass, CHRISTMAS_SWITCH) == STATE_ON


async def test_shows_on_when_looks_at_the_plugs_in_the_group(hass: HomeAssistant):
    await add_fake_plugs(hass, PLUG_A, PLUG_B)
    await add_group(hass, GROUP, [PLUG_A, PLUG_B])
    await create_switch(hass, CHRISTMAS, [GROUP], **{SHOWS_ON_WHEN: SHOWS_ON_WHEN_ALL_PLUGS_ARE_ON})
    await press(hass, TURN_ON, PLUG_A)
    assert state_of(hass, CHRISTMAS_SWITCH) == STATE_OFF
    await press(hass, TURN_ON, PLUG_B)
    assert state_of(hass, CHRISTMAS_SWITCH) == STATE_ON


async def test_a_group_edited_later_is_followed(hass: HomeAssistant):
    switched = await add_fake_plugs(hass, PLUG_A, PLUG_B)
    group = await add_group(hass, GROUP, [PLUG_A])
    await create_switch(hass, CHRISTMAS, [GROUP])
    await change_group(hass, group, [PLUG_B])
    await press(hass, TURN_ON, PLUG_B)
    assert state_of(hass, CHRISTMAS_SWITCH) == STATE_ON
    switched.clear()
    await press(hass, TURN_OFF, CHRISTMAS_SWITCH)
    assert switched == [(TURN_OFF, PLUG_B)]


async def test_a_group_that_loads_after_roleplug_is_found(hass: HomeAssistant):
    switched = await add_fake_plugs(hass, PLUG_A)
    await create_switch(hass, CHRISTMAS, [GROUP])
    assert state_of(hass, CHRISTMAS_SWITCH) == STATE_UNAVAILABLE
    await add_group(hass, GROUP, [PLUG_A])
    await press(hass, TURN_ON, CHRISTMAS_SWITCH)
    assert switched == [(TURN_ON, PLUG_A)]


async def test_a_hardware_group_gets_one_command(hass: HomeAssistant):
    """Zigbee and similar: the group switches its members itself, all together."""
    switched = await add_fake_plugs(hass, PLUG_A, ZIGBEE_GROUP)
    hass.states.async_set(ZIGBEE_GROUP, STATE_OFF, {"group_entities": [PLUG_A]})
    await create_switch(hass, CHRISTMAS, [ZIGBEE_GROUP])
    await press(hass, TURN_ON, CHRISTMAS_SWITCH)
    assert switched == [(TURN_ON, ZIGBEE_GROUP)]


async def test_a_plug_with_its_own_entity_id_attribute_is_not_a_group(hass: HomeAssistant):
    """Some integrations add an entity_id attribute that means something else. Only groups count."""
    from homeassistant.helpers import entity_registry

    odd = entity_registry.async_get(hass).async_get_or_create("switch", "scheduler", "odd", suggested_object_id="odd").entity_id
    hass.states.async_set(odd, STATE_ON, {"entity_id": [PLUG_A]})
    await add_fake_plugs(hass, PLUG_A)
    await create_switch(hass, CHRISTMAS, [odd])
    assert list(hass.states.get(CHRISTMAS_SWITCH).attributes["plugs"]) == [odd]


# ── All at once ───────────────────────────────────────────────────────────
async def test_a_slow_light_does_not_hold_up_the_switches(hass: HomeAssistant):
    await add_fake_plugs(hass, PLUG_A)
    light_may_finish = asyncio.Event()

    async def slow_light(_call) -> None:
        await light_may_finish.wait()

    hass.states.async_set(LIGHT_PLUG, STATE_OFF)
    hass.services.async_register("light", TURN_ON, slow_light)
    await create_switch(hass, CHRISTMAS, [LIGHT_PLUG, PLUG_A])
    switching = hass.async_create_task(
        hass.services.async_call("switch", TURN_ON, {"entity_id": CHRISTMAS_SWITCH}, blocking=True))
    async with asyncio.timeout(TOO_LONG_SECONDS):
        while state_of(hass, PLUG_A) != STATE_ON:
            await asyncio.sleep(0)
    assert not switching.done()
    light_may_finish.set()
    await switching


async def test_a_plug_that_fails_does_not_stop_the_others_but_is_reported(hass: HomeAssistant):
    await add_fake_plugs(hass, PLUG_A)

    async def broken_light(_call) -> None:
        raise ServiceValidationError("broken light")

    hass.states.async_set(LIGHT_PLUG, STATE_OFF)
    hass.services.async_register("light", TURN_ON, broken_light)
    await create_switch(hass, CHRISTMAS, [LIGHT_PLUG, PLUG_A])
    with pytest.raises(ServiceValidationError, match="broken light"):
        await press(hass, TURN_ON, CHRISTMAS_SWITCH)
    assert state_of(hass, PLUG_A) == STATE_ON


# ── Loops ─────────────────────────────────────────────────────────────────
async def test_a_group_containing_the_switch_itself_goes_round_once(hass: HomeAssistant):
    switched = await add_fake_plugs(hass, PLUG_A)
    await add_group(hass, GROUP, [PLUG_A, CHRISTMAS_SWITCH])
    await create_switch(hass, CHRISTMAS, [GROUP])
    await press(hass, TURN_ON, CHRISTMAS_SWITCH)
    assert switched == [(TURN_ON, PLUG_A)]


async def test_a_loop_does_not_leave_the_switch_stuck_on(hass: HomeAssistant):
    """The group is on because the switch is on: so the switch must not be on because the group is."""
    await add_fake_plugs(hass, PLUG_A)
    await add_group(hass, GROUP, [PLUG_A, CHRISTMAS_SWITCH])
    await create_switch(hass, CHRISTMAS, [GROUP])
    await press(hass, TURN_ON, CHRISTMAS_SWITCH)
    await press(hass, TURN_OFF, PLUG_A)
    assert state_of(hass, CHRISTMAS_SWITCH) == STATE_OFF
    assert state_of(hass, GROUP) == STATE_OFF


async def test_two_switches_in_each_others_groups(hass: HomeAssistant):
    switched = await add_fake_plugs(hass, PLUG_A, PLUG_B)
    await add_group(hass, GROUP, [PLUG_A, VALENTINES_SWITCH])
    await add_group(hass, OTHER_GROUP, [PLUG_B, CHRISTMAS_SWITCH])
    await create_switch(hass, CHRISTMAS, [GROUP])
    await create_switch(hass, VALENTINES, [OTHER_GROUP])
    await press(hass, TURN_ON, CHRISTMAS_SWITCH)
    assert sorted(switched) == [(TURN_ON, PLUG_A), (TURN_ON, PLUG_B)]
    await press(hass, TURN_OFF, PLUG_A)
    await press(hass, TURN_OFF, PLUG_B)
    assert state_of(hass, CHRISTMAS_SWITCH) == STATE_OFF
    assert state_of(hass, VALENTINES_SWITCH) == STATE_OFF


async def test_a_custom_switch_that_turns_this_one_on_is_stopped(hass: HomeAssistant):
    """Nothing can be looked inside here, so this is the loop guard's job."""
    await add_fake_plugs(hass, PLUG_A)
    times = []

    async def turn_christmas_on(_call) -> None:
        times.append(1)
        await hass.services.async_call("switch", TURN_ON, {"entity_id": CHRISTMAS_SWITCH}, blocking=True)

    hass.states.async_set("fan.custom", STATE_OFF)
    hass.services.async_register("fan", TURN_ON, turn_christmas_on)
    await create_switch(hass, CHRISTMAS, [PLUG_A, "fan.custom"])
    await press(hass, TURN_ON, CHRISTMAS_SWITCH)
    assert len(times) == 1


async def test_an_automation_answering_with_the_opposite_is_not_stopped(hass: HomeAssistant):
    """When the plug comes on, something turns the switch straight off again: that must still work."""
    await add_fake_plugs(hass, PLUG_A)
    await create_switch(hass, CHRISTMAS, [PLUG_A])

    @callback
    def turn_it_off_again(event) -> None:
        if event.data["new_state"].state == STATE_ON:
            hass.async_create_task(hass.services.async_call("switch", TURN_OFF, {"entity_id": CHRISTMAS_SWITCH}))

    async_track_state_change_event(hass, [CHRISTMAS_SWITCH], turn_it_off_again)
    await press(hass, TURN_ON, CHRISTMAS_SWITCH)
    assert state_of(hass, PLUG_A) == STATE_OFF


# ── Virtual switches inside a group ───────────────────────────────────────
async def test_a_put_away_switch_inside_a_group_stays_off(hass: HomeAssistant):
    switched = await add_fake_plugs(hass, PLUG_A, PLUG_B)
    await create_switch(hass, VALENTINES, [PLUG_B])
    await add_group(hass, GROUP, [PLUG_A, VALENTINES_SWITCH])
    await create_switch(hass, CHRISTMAS, [GROUP])
    await press(hass, TURN_OFF, VALENTINES_IN_SERVICE)
    await press(hass, TURN_ON, CHRISTMAS_SWITCH)
    assert switched == [(TURN_ON, PLUG_A)]
    await press(hass, TURN_ON, VALENTINES_IN_SERVICE)
    await press(hass, TURN_ON, CHRISTMAS_SWITCH)
    assert (TURN_ON, PLUG_B) in switched


async def test_a_switch_and_the_group_it_is_in_can_both_be_in_service(hass: HomeAssistant):
    """As before: controlling Valentine's through a group isn't fighting it over a plug."""
    await add_fake_plugs(hass, PLUG_A, PLUG_B)
    await create_switch(hass, VALENTINES, [PLUG_B])
    await add_group(hass, GROUP, [PLUG_A, VALENTINES_SWITCH])
    await create_switch(hass, CHRISTMAS, [GROUP])
    assert state_of(hass, VALENTINES_IN_SERVICE) == STATE_ON
    assert state_of(hass, CHRISTMAS_IN_SERVICE) == STATE_ON


# ── Only one in service on a shared plug ──────────────────────────────────
async def group_and_plug_in_it(hass: HomeAssistant) -> tuple[str, str]:
    """Christmas has a group; Valentine's has one of the plugs in it."""
    await add_fake_plugs(hass, PLUG_A, PLUG_B)
    await add_group(hass, GROUP, [PLUG_A, PLUG_B])
    return await create_switch(hass, CHRISTMAS, [GROUP]), await create_switch(hass, VALENTINES, [PLUG_A])


async def test_a_group_cannot_hide_a_shared_plug(hass: HomeAssistant):
    await group_and_plug_in_it(hass)
    assert state_of(hass, CHRISTMAS_IN_SERVICE) == STATE_ON
    assert state_of(hass, VALENTINES_IN_SERVICE) == STATE_OFF
    with pytest.raises(ServiceValidationError):
        await press(hass, TURN_ON, VALENTINES_IN_SERVICE)


async def test_put_in_service_swaps_with_a_switch_sharing_through_a_group(hass: HomeAssistant):
    await group_and_plug_in_it(hass)
    await hass.services.async_call(DOMAIN, "put_in_service", {"entity_id": VALENTINES_IN_SERVICE}, blocking=True)
    assert state_of(hass, VALENTINES_IN_SERVICE) == STATE_ON
    assert state_of(hass, CHRISTMAS_IN_SERVICE) == STATE_OFF


async def test_a_plug_in_a_hardware_group_is_shared_too(hass: HomeAssistant):
    await add_fake_plugs(hass, PLUG_A, ZIGBEE_GROUP)
    hass.states.async_set(ZIGBEE_GROUP, STATE_OFF, {"group_entities": [PLUG_A]})
    await create_switch(hass, CHRISTMAS, [ZIGBEE_GROUP])
    await create_switch(hass, VALENTINES, [PLUG_A])
    assert state_of(hass, VALENTINES_IN_SERVICE) == STATE_OFF


async def test_a_shared_plug_is_seen_even_while_the_group_is_offline(hass: HomeAssistant):
    await add_fake_plugs(hass, PLUG_A)
    await add_group(hass, GROUP, [PLUG_A])
    await create_switch(hass, CHRISTMAS, [GROUP])
    await unplug(hass, PLUG_A)
    assert state_of(hass, GROUP) == STATE_UNAVAILABLE
    await create_switch(hass, VALENTINES, [PLUG_A])
    assert state_of(hass, VALENTINES_IN_SERVICE) == STATE_OFF


async def test_an_edit_that_causes_sharing_takes_neither_out_of_service(hass: HomeAssistant, hass_ws_client):
    """Not even after a restart. The page says so instead."""
    await start_web_server(hass)
    await add_fake_plugs(hass, PLUG_A, PLUG_B)
    group = await add_group(hass, GROUP, [PLUG_B])
    christmas = await create_switch(hass, CHRISTMAS, [GROUP])
    await create_switch(hass, VALENTINES, [PLUG_A])
    await change_group(hass, group, [PLUG_A, PLUG_B])
    assert await hass.config_entries.async_reload(roleplug_entry(hass).entry_id)
    await hass.async_block_till_done()
    assert state_of(hass, CHRISTMAS_IN_SERVICE) == STATE_ON
    assert state_of(hass, VALENTINES_IN_SERVICE) == STATE_ON
    details = (await ask(hass, hass_ws_client, SWITCH_DETAILS, switch_id=christmas))["result"]
    assert [other["name"] for other in details["plugs"][0]["shared_with"]] == [VALENTINES]


async def test_a_switch_sharing_through_an_edited_group_can_still_be_renamed(hass: HomeAssistant, hass_ws_client):
    """The page sends every setting when saving. Only new plugs are checked, not the ones it has."""
    await start_web_server(hass)
    await add_fake_plugs(hass, PLUG_A, PLUG_B)
    group = await add_group(hass, GROUP, [PLUG_B])
    christmas = await create_switch(hass, CHRISTMAS, [GROUP])
    await create_switch(hass, VALENTINES, [PLUG_A])
    await change_group(hass, group, [PLUG_A, PLUG_B])
    reply = await ask(hass, hass_ws_client, UPDATE_SWITCH, switch_id=christmas, settings={"name": "Xmas", PLUGS: [GROUP]})
    assert reply["result"] == {"saved": True}


async def test_a_restart_still_never_brings_back_two_on_the_same_assigned_plug(hass: HomeAssistant):
    mock_restore_cache(hass, [State(CHRISTMAS_IN_SERVICE, STATE_ON), State(VALENTINES_IN_SERVICE, STATE_ON)])
    await add_fake_plugs(hass, PLUG_A)
    await create_switch(hass, CHRISTMAS, [PLUG_A])
    await create_switch(hass, VALENTINES, [PLUG_A])
    assert [state_of(hass, CHRISTMAS_IN_SERVICE), state_of(hass, VALENTINES_IN_SERVICE)] == [STATE_ON, STATE_OFF]


# ── What the page is told ─────────────────────────────────────────────────
async def test_page_refuses_a_group_with_a_plug_in_service_elsewhere(hass: HomeAssistant, hass_ws_client):
    await start_web_server(hass)
    await add_fake_plugs(hass, PLUG_A, PLUG_B, PLUG_C)
    await add_group(hass, GROUP, [PLUG_A, PLUG_B])
    await create_switch(hass, CHRISTMAS, [PLUG_A])
    valentines = await create_switch(hass, VALENTINES, [PLUG_C])
    reply = await ask(hass, hass_ws_client, UPDATE_SWITCH, switch_id=valentines, settings={PLUGS: [PLUG_C, GROUP]})
    assert reply["result"]["problems"] == {PLUGS: "plug_is_in_service_elsewhere"}
    assert [other["name"] for other in reply["result"]["in_the_way"]] == [CHRISTMAS]


async def test_page_is_told_which_plugs_are_groups_and_which_loop(hass: HomeAssistant, hass_ws_client):
    await start_web_server(hass)
    await add_fake_plugs(hass, PLUG_A, PLUG_B)
    await add_group(hass, GROUP, [PLUG_A, CHRISTMAS_SWITCH])
    await add_group(hass, OTHER_GROUP, [PLUG_B])
    christmas = await create_switch(hass, CHRISTMAS, [GROUP, OTHER_GROUP, PLUG_B])
    details = (await ask(hass, hass_ws_client, SWITCH_DETAILS, switch_id=christmas))["result"]
    assert [(plug["is_group"], plug["loops_back"]) for plug in details["plugs"]] == [(True, True), (True, False), (False, False)]
    choices = (await ask(hass, hass_ws_client, ADD_CHOICES))["result"]["plugs"]
    assert {plug["entity_id"]: plug["is_group"] for plug in choices} == {GROUP: True, OTHER_GROUP: True, PLUG_A: False, PLUG_B: False}


async def test_a_switch_without_groups_works_as_before(hass: HomeAssistant):
    switched = await add_fake_plugs(hass, PLUG_A, PLUG_B)
    christmas = await create_switch(hass, CHRISTMAS, [PLUG_A, PLUG_B])
    await press(hass, TURN_ON, CHRISTMAS_SWITCH)
    assert sorted(switched) == [(TURN_ON, PLUG_A), (TURN_ON, PLUG_B)]
    await unplug(hass, PLUG_A)
    assert state_of(hass, CHRISTMAS_SWITCH) == STATE_ON
    await set_plug(hass, PLUG_B, STATE_OFF)
    assert state_of(hass, CHRISTMAS_SWITCH) == STATE_OFF
    await change_switch(hass, christmas, **{PLUGS: [PLUG_B]})
    assert list(hass.states.get(CHRISTMAS_SWITCH).attributes["plugs"]) == [PLUG_B]
