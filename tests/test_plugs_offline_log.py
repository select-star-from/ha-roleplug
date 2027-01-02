"""What Home Assistant's log says when a virtual switch loses all its plugs: once, and once when one is back."""

import logging

import pytest
from homeassistant.const import EVENT_HOMEASSISTANT_STARTED
from homeassistant.core import CoreState, HomeAssistant

from .fake_plugs import PLUG_A, PLUG_B, add_fake_plugs
from .roleplug_setup import create_switch, running_switch

PORCH = "Porch Lights"
OFFLINE = "Porch Lights is unavailable: all its plugs are offline"
BACK = "Porch Lights is available again: a plug is back online"
ON, UNAVAILABLE = "on", "unavailable"


@pytest.fixture(autouse=True)
def log_info(caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.INFO, logger="custom_components.roleplug")


async def report(hass: HomeAssistant, state: str, *plugs: str) -> None:
    for plug in plugs:
        hass.states.async_set(plug, state)
    await hass.async_block_till_done()


async def test_losing_every_plug_is_logged_once_and_so_is_coming_back(hass: HomeAssistant, caplog):
    await add_fake_plugs(hass, PLUG_A, PLUG_B)
    await create_switch(hass, PORCH, [PLUG_A, PLUG_B])
    await report(hass, UNAVAILABLE, PLUG_A)
    assert OFFLINE not in caplog.text  # the other one still works
    await report(hass, UNAVAILABLE, PLUG_B)
    await report(hass, "unknown", PLUG_A)
    assert caplog.text.count(OFFLINE) == 1
    assert BACK not in caplog.text
    await report(hass, ON, PLUG_A, PLUG_B)
    assert caplog.text.count(OFFLINE) == 1
    assert caplog.text.count(BACK) == 1


async def test_out_of_service_nothing_is_logged(hass: HomeAssistant, caplog):
    await add_fake_plugs(hass, PLUG_A)
    porch = await create_switch(hass, PORCH, [PLUG_A])
    running_switch(hass, porch).set_in_service(False)
    await report(hass, UNAVAILABLE, PLUG_A)
    await report(hass, ON, PLUG_A)
    assert OFFLINE not in caplog.text
    assert BACK not in caplog.text


async def test_putting_it_away_while_offline_does_not_say_it_is_back(hass: HomeAssistant, caplog):
    await add_fake_plugs(hass, PLUG_A)
    porch = await create_switch(hass, PORCH, [PLUG_A])
    await report(hass, UNAVAILABLE, PLUG_A)
    running_switch(hass, porch).set_in_service(False)
    assert BACK not in caplog.text


async def test_a_switch_without_plugs_is_not_offline(hass: HomeAssistant, caplog):
    await create_switch(hass, PORCH, [])
    assert OFFLINE not in caplog.text


async def test_plugs_that_load_late_are_only_logged_if_still_missing_once_started(hass: HomeAssistant, caplog):
    await add_fake_plugs(hass, PLUG_A)
    hass.set_state(CoreState.starting)
    await create_switch(hass, PORCH, [PLUG_A])
    await report(hass, UNAVAILABLE, PLUG_A)
    assert OFFLINE not in caplog.text
    hass.set_state(CoreState.running)
    hass.bus.async_fire(EVENT_HOMEASSISTANT_STARTED)
    await hass.async_block_till_done()
    assert caplog.text.count(OFFLINE) == 1


async def test_put_back_in_service_while_offline_is_logged(hass: HomeAssistant, caplog):
    await add_fake_plugs(hass, PLUG_A)
    porch = await create_switch(hass, PORCH, [PLUG_A])
    running_switch(hass, porch).set_in_service(False)
    await report(hass, UNAVAILABLE, PLUG_A)
    running_switch(hass, porch).set_in_service(True)
    assert caplog.text.count(OFFLINE) == 1
