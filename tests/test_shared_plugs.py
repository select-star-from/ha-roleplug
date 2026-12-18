"""End-to-end tests for shared plugs: several switches may share a plug, only one is in service.

The rule these tests keep in place: whatever path you take (the In service toggle,
the Shared plugs section, the Put in service action, a restart, a setup edit),
two switches sharing a plug are never in service at the same time.
"""

import pytest
from homeassistant.const import STATE_OFF, STATE_ON, STATE_UNAVAILABLE
from homeassistant.core import HomeAssistant, State
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.exceptions import ServiceValidationError
from pytest_homeassistant_custom_component.common import MockConfigEntry, mock_restore_cache

from custom_components.virtual_switches.settings_keys import (
    DEFAULT_SETTINGS,
    DOMAIN,
    NAME,
    PLUGS,
    SHOW_AS,
    SHOW_AS_SWITCH,
)

from .fake_plugs import PLUG_A, PLUG_B, add_fake_plugs

LEDS = PLUG_A
OTHER_PLUG = PLUG_B
CHRISTMAS = "Christmas Lights"
VALENTINES = "Valentines Lights"
GARDEN = "Garden Lights"
CHRISTMAS_IN_SERVICE = "switch.christmas_lights_in_service"
VALENTINES_IN_SERVICE = "switch.valentines_lights_in_service"
GARDEN_IN_SERVICE = "switch.garden_lights_in_service"
VALENTINES_SWITCH = "switch.valentines_lights"
SHARED_PLUGS = "shared_plugs"
WHICH_IS_IN_SERVICE = "in_service"
NONE_IN_SERVICE = "none"


async def create_switch(hass: HomeAssistant, name: str, plugs: list[str]) -> MockConfigEntry:
    entry = MockConfigEntry(
        domain=DOMAIN,
        title=name,
        data={SHOW_AS: SHOW_AS_SWITCH},
        options={**DEFAULT_SETTINGS, NAME: name, PLUGS: plugs},
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


async def press(hass: HomeAssistant, service: str, entity_id: str) -> None:
    await hass.services.async_call("switch", service, {"entity_id": entity_id}, blocking=True)
    await hass.async_block_till_done()


async def put_in_service(hass: HomeAssistant, entity_id: str) -> None:
    await hass.services.async_call(DOMAIN, "put_in_service", {"entity_id": entity_id}, blocking=True)
    await hass.async_block_till_done()


def state_of(hass: HomeAssistant, entity_id: str) -> str:
    return hass.states.get(entity_id).state


def never_both_in_service(hass: HomeAssistant) -> bool:
    return not (
        state_of(hass, CHRISTMAS_IN_SERVICE) == STATE_ON
        and state_of(hass, VALENTINES_IN_SERVICE) == STATE_ON
    )


async def christmas_and_valentines(hass: HomeAssistant):
    """Christmas Lights first (in service), then Valentine's Lights on the same LEDs."""
    await add_fake_plugs(hass, LEDS, OTHER_PLUG)
    christmas = await create_switch(hass, CHRISTMAS, [LEDS])
    valentines = await create_switch(hass, VALENTINES, [LEDS])
    return christmas, valentines


async def test_two_switches_can_share_a_plug(hass: HomeAssistant):
    await christmas_and_valentines(hass)
    assert hass.states.get(CHRISTMAS_IN_SERVICE) is not None
    assert hass.states.get(VALENTINES_IN_SERVICE) is not None


async def test_new_switch_sharing_an_in_service_plug_starts_out_of_service(hass: HomeAssistant):
    await christmas_and_valentines(hass)
    assert state_of(hass, CHRISTMAS_IN_SERVICE) == STATE_ON
    assert state_of(hass, VALENTINES_IN_SERVICE) == STATE_OFF
    assert state_of(hass, VALENTINES_SWITCH) == STATE_UNAVAILABLE


async def test_new_switch_on_its_own_plug_starts_in_service(hass: HomeAssistant):
    await christmas_and_valentines(hass)
    await create_switch(hass, GARDEN, [OTHER_PLUG])
    assert state_of(hass, GARDEN_IN_SERVICE) == STATE_ON


async def test_in_service_toggle_refuses_while_another_switch_holds_the_plug(hass: HomeAssistant):
    await christmas_and_valentines(hass)
    with pytest.raises(ServiceValidationError) as refused:
        await press(hass, "turn_on", VALENTINES_IN_SERVICE)
    assert refused.value.translation_placeholders == {
        "plug": LEDS,
        "other_switch": CHRISTMAS,
        "this_switch": VALENTINES,
    }
    assert state_of(hass, VALENTINES_IN_SERVICE) == STATE_OFF
    assert never_both_in_service(hass)


async def test_in_service_toggle_works_once_the_other_is_out_of_service(hass: HomeAssistant):
    await christmas_and_valentines(hass)
    await press(hass, "turn_off", CHRISTMAS_IN_SERVICE)
    await press(hass, "turn_on", VALENTINES_IN_SERVICE)
    assert state_of(hass, VALENTINES_IN_SERVICE) == STATE_ON
    assert never_both_in_service(hass)


async def test_put_in_service_action_swaps_in_one_step(hass: HomeAssistant):
    await christmas_and_valentines(hass)
    await put_in_service(hass, VALENTINES_SWITCH)
    assert state_of(hass, VALENTINES_IN_SERVICE) == STATE_ON
    assert state_of(hass, CHRISTMAS_IN_SERVICE) == STATE_OFF


async def test_put_in_service_action_leaves_switches_on_other_plugs_alone(hass: HomeAssistant):
    await christmas_and_valentines(hass)
    await create_switch(hass, GARDEN, [OTHER_PLUG])
    await put_in_service(hass, VALENTINES_IN_SERVICE)
    assert state_of(hass, GARDEN_IN_SERVICE) == STATE_ON


async def test_put_in_service_action_refuses_other_entities(hass: HomeAssistant):
    await christmas_and_valentines(hass)
    with pytest.raises(ServiceValidationError):
        await put_in_service(hass, LEDS)


async def test_shared_plugs_section_only_appears_when_plugs_are_shared(hass: HomeAssistant):
    await add_fake_plugs(hass, LEDS, OTHER_PLUG)
    garden = await create_switch(hass, GARDEN, [OTHER_PLUG])
    result = await hass.config_entries.options.async_init(garden.entry_id)
    assert SHARED_PLUGS not in result["menu_options"]


async def test_shared_plugs_section_swaps_which_switch_is_in_service(hass: HomeAssistant):
    christmas, valentines = await christmas_and_valentines(hass)
    result = await hass.config_entries.options.async_init(christmas.entry_id)
    assert SHARED_PLUGS in result["menu_options"]
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"next_step_id": SHARED_PLUGS}
    )
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {WHICH_IS_IN_SERVICE: valentines.entry_id}
    )
    await hass.async_block_till_done()
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert state_of(hass, VALENTINES_IN_SERVICE) == STATE_ON
    assert state_of(hass, CHRISTMAS_IN_SERVICE) == STATE_OFF


async def test_shared_plugs_section_can_take_them_all_out_of_service(hass: HomeAssistant):
    christmas, _ = await christmas_and_valentines(hass)
    result = await hass.config_entries.options.async_init(christmas.entry_id)
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"next_step_id": SHARED_PLUGS}
    )
    await hass.config_entries.options.async_configure(
        result["flow_id"], {WHICH_IS_IN_SERVICE: NONE_IN_SERVICE}
    )
    await hass.async_block_till_done()
    assert state_of(hass, CHRISTMAS_IN_SERVICE) == STATE_OFF
    assert state_of(hass, VALENTINES_IN_SERVICE) == STATE_OFF


async def test_restart_never_brings_back_two_in_service(hass: HomeAssistant):
    """Even if both were somehow saved as in service, only the first to start gets it."""
    mock_restore_cache(
        hass, [State(CHRISTMAS_IN_SERVICE, STATE_ON), State(VALENTINES_IN_SERVICE, STATE_ON)]
    )
    await christmas_and_valentines(hass)
    assert state_of(hass, CHRISTMAS_IN_SERVICE) == STATE_ON
    assert state_of(hass, VALENTINES_IN_SERVICE) == STATE_OFF


async def test_removing_the_shared_plug_ends_the_sharing(hass: HomeAssistant):
    christmas, valentines = await christmas_and_valentines(hass)
    hass.config_entries.async_update_entry(valentines, options={**valentines.options, PLUGS: [OTHER_PLUG]})
    await hass.async_block_till_done()
    await press(hass, "turn_on", VALENTINES_IN_SERVICE)
    assert state_of(hass, VALENTINES_IN_SERVICE) == STATE_ON
    assert state_of(hass, CHRISTMAS_IN_SERVICE) == STATE_ON
