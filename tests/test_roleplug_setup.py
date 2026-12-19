"""Tests for installing RolePlug and for the virtual switches living inside it.

Installing RolePlug only installs it: no switch is created and no form is forced
on you. Each virtual switch is added afterwards from RolePlug's page, gets its
own device, and takes its device and entities with it when it is deleted.
"""

from homeassistant import config_entries
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import device_registry, entity_registry

from custom_components.roleplug.settings_keys import DOMAIN, INTEGRATION_TITLE

from .fake_plugs import PLUG_A, PLUG_B, add_fake_plugs
from .roleplug_setup import create_switch, install_roleplug, remove_switch, roleplug_entry

PORCH = "Porch Lights"
TREE = "Tree"
PORCH_SWITCH = "switch.porch_lights"
TREE_SWITCH = "switch.tree"
NO_SWITCHES = 0
ONE_ENTRY = 1


async def start_installing(hass: HomeAssistant):
    """Devices & services > Add integration > RolePlug."""
    return await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )


async def test_installing_finishes_straight_away_without_adding_a_switch(hass: HomeAssistant):
    result = await start_installing(hass)
    await hass.async_block_till_done()
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == INTEGRATION_TITLE
    assert len(roleplug_entry(hass).subentries) == NO_SWITCHES


async def test_roleplug_can_only_be_installed_once(hass: HomeAssistant):
    await install_roleplug(hass)
    result = await start_installing(hass)
    assert result["type"] is FlowResultType.ABORT
    assert len(hass.config_entries.async_entries(DOMAIN)) == ONE_ENTRY


async def test_each_switch_gets_its_own_device_tied_to_its_own_sub_entry(hass: HomeAssistant):
    await add_fake_plugs(hass, PLUG_A, PLUG_B)
    porch_id = await create_switch(hass, PORCH, [PLUG_A])
    tree_id = await create_switch(hass, TREE, [PLUG_B])

    entities = entity_registry.async_get(hass)
    devices = device_registry.async_get(hass)
    porch_device = devices.async_get(entities.async_get(PORCH_SWITCH).device_id)
    tree_device = devices.async_get(entities.async_get(TREE_SWITCH).device_id)
    entry_id = roleplug_entry(hass).entry_id

    assert porch_device.id != tree_device.id
    assert porch_device.config_entry_id == tree_device.config_entry_id == entry_id
    assert porch_device.config_subentry_id == porch_id
    assert tree_device.config_subentry_id == tree_id
    assert entities.async_get(PORCH_SWITCH).config_subentry_id == porch_id


async def test_deleting_a_switch_removes_its_device_and_leaves_the_others(hass: HomeAssistant):
    await add_fake_plugs(hass, PLUG_A, PLUG_B)
    porch_id = await create_switch(hass, PORCH, [PLUG_A])
    await create_switch(hass, TREE, [PLUG_B])

    await remove_switch(hass, porch_id)

    assert entity_registry.async_get(hass).async_get(PORCH_SWITCH) is None
    assert hass.states.get(PORCH_SWITCH) is None
    assert hass.states.get(TREE_SWITCH) is not None
