"""Tests for diagnostics.py: the file "Download diagnostics" gives, to attach to a bug report."""

import json

from homeassistant.core import HomeAssistant
from homeassistant.helpers.json import ExtendedJSONEncoder

from custom_components.roleplug.device import find_device
from custom_components.roleplug.diagnostics import (
    async_get_config_entry_diagnostics,
    async_get_device_diagnostics,
)
from custom_components.roleplug.settings_keys import PLUGS

from .fake_plugs import PLUG_A, PLUG_B, add_fake_plugs, unplug
from .roleplug_setup import create_switch, remove_switch, roleplug_entry, running_switch

PORCH = "Porch Lights"
TREE = "Tree"


async def test_diagnostics_describe_every_switch_by_name(hass: HomeAssistant):
    await add_fake_plugs(hass, PLUG_A, PLUG_B)
    await create_switch(hass, PORCH, [PLUG_A])
    tree = await create_switch(hass, TREE, [PLUG_B])
    running_switch(hass, tree).set_in_service(False)
    await unplug(hass, PLUG_A)
    described = await async_get_config_entry_diagnostics(hass, roleplug_entry(hass))
    assert set(described) == {PORCH, TREE}
    assert described[PORCH]["settings"][PLUGS] == [PLUG_A]
    assert described[PORCH]["plug_states"] == {PLUG_A: "unavailable"}
    assert described[PORCH]["switch_state"] == "unavailable"
    assert described[PORCH]["in_service"] is True
    assert described[TREE]["in_service"] is False
    assert json.dumps(described, cls=ExtendedJSONEncoder)  # it has to fit in a file


async def test_a_devices_diagnostics_describe_only_that_switch(hass: HomeAssistant):
    await add_fake_plugs(hass, PLUG_A, PLUG_B)
    porch = await create_switch(hass, PORCH, [PLUG_A])
    await create_switch(hass, TREE, [PLUG_B])
    entry = roleplug_entry(hass)
    device = find_device(hass, entry.entry_id, porch)
    described = await async_get_device_diagnostics(hass, entry, device)
    assert described["settings"][PLUGS] == [PLUG_A]
    await remove_switch(hass, porch)
    assert await async_get_device_diagnostics(hass, entry, device) == {}
