"""End-to-end tests for dimming: a virtual light with dimmers behind it, driven like a dashboard does."""

from datetime import timedelta
from typing import Any

from homeassistant.const import STATE_OFF, STATE_ON, STATE_UNAVAILABLE
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry
from homeassistant.util import dt as dt_util
from pytest_homeassistant.common import async_fire_time_changed

from custom_components.roleplug.dimming import SETTLING_SECONDS
from custom_components.roleplug.settings_keys import (
    PLUGS,
    SHOW_AS,
    SHOW_AS_LIGHT,
    VIRTUAL_SWITCHES,
)

from .fake_plugs import (
    DIMMER,
    FULL,
    LIGHT_PLUG,
    OTHER_DIMMER,
    PLUG_A,
    TURN_OFF,
    TURN_ON,
    add_fake_dimmers,
    add_fake_plugs,
)
from .roleplug_setup import change_switch, create_switch, running_switch

PORCH, PORCH_LIGHT = "Porch", "light.porch"
CHRISTMAS, CHRISTMAS_LIGHT = "Christmas", "light.christmas"
FORTY_PERCENT = 102
EIGHTY_PERCENT = 204
FADE_SECONDS = 30
AS_LIGHT = {SHOW_AS: SHOW_AS_LIGHT}


async def act(hass: HomeAssistant, light: str, action: str = TURN_ON, **data: Any) -> None:
    await hass.services.async_call("light", action, {"entity_id": light, **data}, blocking=True)
    await hass.async_block_till_done()


async def wait_until_settled(hass: HomeAssistant) -> None:
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=SETTLING_SECONDS + 1))
    await hass.async_block_till_done()


def shown(hass: HomeAssistant, light: str) -> int | None:
    return hass.states.get(light).attributes.get("brightness")


def modes(hass: HomeAssistant, light: str) -> list[str]:
    return list(hass.states.get(light).attributes["supported_color_modes"])


async def test_forty_percent_dims_every_dimmer_and_just_turns_the_others_on(hass: HomeAssistant):
    dimmer, other, _ = await add_fake_dimmers(hass, DIMMER, OTHER_DIMMER, LIGHT_PLUG)
    await create_switch(hass, PORCH, [DIMMER, OTHER_DIMMER, LIGHT_PLUG], **AS_LIGHT)
    assert modes(hass, PORCH_LIGHT) == ["brightness"]
    await act(hass, PORCH_LIGHT, brightness_pct=40)
    assert (dimmer.brightness, other.brightness) == (FORTY_PERCENT, FORTY_PERCENT)
    assert hass.states.get(LIGHT_PLUG).state == STATE_ON
    assert shown(hass, PORCH_LIGHT) == FORTY_PERCENT


async def test_without_a_dimmer_it_only_turns_on_and_off(hass: HomeAssistant):
    await add_fake_plugs(hass, PLUG_A, LIGHT_PLUG)
    await create_switch(hass, PORCH, [PLUG_A, LIGHT_PLUG], **AS_LIGHT)
    assert modes(hass, PORCH_LIGHT) == ["onoff"]
    await act(hass, PORCH_LIGHT, brightness_pct=40)
    assert hass.states.get(PLUG_A).state == STATE_ON


async def test_turning_on_leaves_the_level_to_the_plug(hass: HomeAssistant):
    dimmer, = await add_fake_dimmers(hass, DIMMER)
    await dimmer.dim_by_hand(EIGHTY_PERCENT)
    await create_switch(hass, PORCH, [DIMMER], **AS_LIGHT)
    await act(hass, PORCH_LIGHT, TURN_OFF)
    assert shown(hass, PORCH_LIGHT) is None
    await act(hass, PORCH_LIGHT)
    assert shown(hass, PORCH_LIGHT) == dimmer.brightness == EIGHTY_PERCENT


async def test_it_shows_what_was_asked_for_until_a_plug_is_dimmed_on_its_own(hass: HomeAssistant):
    dimmer, _ = await add_fake_dimmers(hass, DIMMER, OTHER_DIMMER)
    await create_switch(hass, PORCH, [DIMMER, OTHER_DIMMER], **AS_LIGHT)
    await act(hass, PORCH_LIGHT, brightness=FORTY_PERCENT)
    await dimmer.dim_by_hand(FORTY_PERCENT - 40)  # still on its way
    assert shown(hass, PORCH_LIGHT) == FORTY_PERCENT
    await dimmer.dim_by_hand(FORTY_PERCENT - 2)  # there, as near as it can count
    await wait_until_settled(hass)
    assert shown(hass, PORCH_LIGHT) == FORTY_PERCENT
    await dimmer.dim_by_hand(EIGHTY_PERCENT)
    assert shown(hass, PORCH_LIGHT) == (FORTY_PERCENT + EIGHTY_PERCENT) / 2


async def test_a_plug_that_never_got_there_shows_after_a_while_by_itself(hass: HomeAssistant):
    dimmer, = await add_fake_dimmers(hass, DIMMER)
    await create_switch(hass, PORCH, [DIMMER], **AS_LIGHT)
    await act(hass, PORCH_LIGHT, brightness=FORTY_PERCENT)
    await dimmer.dim_by_hand(FULL)
    assert shown(hass, PORCH_LIGHT) == FORTY_PERCENT
    await wait_until_settled(hass)
    assert shown(hass, PORCH_LIGHT) == FULL


async def test_brightness_zero_turns_it_off(hass: HomeAssistant):
    await add_fake_dimmers(hass, DIMMER)
    await create_switch(hass, PORCH, [DIMMER], **AS_LIGHT)
    await act(hass, PORCH_LIGHT, brightness=FORTY_PERCENT)
    await act(hass, PORCH_LIGHT, brightness=0)
    assert hass.states.get(DIMMER).state == hass.states.get(PORCH_LIGHT).state == STATE_OFF


async def test_a_fade_goes_along_both_ways(hass: HomeAssistant):
    dimmer, = await add_fake_dimmers(hass, DIMMER)
    await create_switch(hass, PORCH, [DIMMER], **AS_LIGHT)
    await act(hass, PORCH_LIGHT, brightness=FORTY_PERCENT, transition=FADE_SECONDS)
    await act(hass, PORCH_LIGHT, TURN_OFF, transition=FADE_SECONDS)
    assert dimmer.fades == [FADE_SECONDS, FADE_SECONDS]


async def test_an_offline_dimmer_still_counts_as_able_to_dim(hass: HomeAssistant):
    dimmer, _ = await add_fake_dimmers(hass, DIMMER, LIGHT_PLUG)
    await create_switch(hass, PORCH, [DIMMER, LIGHT_PLUG], **AS_LIGHT)
    await dimmer.go_offline()
    assert hass.states.get(DIMMER).state == STATE_UNAVAILABLE
    assert modes(hass, PORCH_LIGHT) == ["brightness"]


async def test_a_dimmer_that_has_not_loaded_yet_counts_too(hass: HomeAssistant):
    """While Home Assistant starts, it only remembers what the plug could do."""
    dimmer = entity_registry.async_get(hass).async_get_or_create(
        "light", "some_brand", "dimmer", capabilities={"supported_color_modes": ["brightness"]}
    ).entity_id
    switch_id = await create_switch(hass, PORCH, [dimmer], **AS_LIGHT)
    assert running_switch(hass, switch_id).can_dim


async def test_swapping_the_dimmer_changes_what_it_can_do(hass: HomeAssistant):
    await add_fake_dimmers(hass, DIMMER, LIGHT_PLUG)
    porch = await create_switch(hass, PORCH, [DIMMER], **AS_LIGHT)
    await change_switch(hass, porch, **{PLUGS: [LIGHT_PLUG]})
    assert modes(hass, PORCH_LIGHT) == ["onoff"]


async def test_dimming_reaches_the_virtual_switches_in_it(hass: HomeAssistant):
    dimmer, _ = await add_fake_dimmers(hass, DIMMER, OTHER_DIMMER)
    porch = await create_switch(hass, PORCH, [DIMMER], **AS_LIGHT)
    await create_switch(hass, CHRISTMAS, [OTHER_DIMMER], **AS_LIGHT, **{VIRTUAL_SWITCHES: [porch]})
    await act(hass, CHRISTMAS_LIGHT, brightness=FORTY_PERCENT)
    assert dimmer.brightness == shown(hass, PORCH_LIGHT) == shown(hass, CHRISTMAS_LIGHT) == FORTY_PERCENT


async def test_plainly_turned_on_it_shows_the_plugs_own_level_at_once(hass: HomeAssistant):
    dimmer, = await add_fake_dimmers(hass, DIMMER)
    await create_switch(hass, PORCH, [DIMMER], **AS_LIGHT)
    await act(hass, PORCH_LIGHT, brightness=FORTY_PERCENT)
    await dimmer.dim_by_hand(EIGHTY_PERCENT)
    await act(hass, PORCH_LIGHT)
    assert shown(hass, PORCH_LIGHT) == EIGHTY_PERCENT


async def test_a_new_fade_is_not_cut_short_by_the_one_before(hass: HomeAssistant):
    dimmer, = await add_fake_dimmers(hass, DIMMER)
    await create_switch(hass, PORCH, [DIMMER], **AS_LIGHT)
    await act(hass, PORCH_LIGHT, brightness=FORTY_PERCENT)
    await act(hass, PORCH_LIGHT, brightness=EIGHTY_PERCENT, transition=FADE_SECONDS)
    await dimmer.dim_by_hand(FORTY_PERCENT)  # still on its way
    await wait_until_settled(hass)
    assert shown(hass, PORCH_LIGHT) == EIGHTY_PERCENT


async def test_the_light_says_which_plugs_are_behind_it(hass: HomeAssistant):
    await add_fake_dimmers(hass, DIMMER)
    await create_switch(hass, PORCH, [DIMMER], **AS_LIGHT)
    assert hass.states.get(PORCH_LIGHT).attributes["plugs"] == {DIMMER: STATE_OFF}
