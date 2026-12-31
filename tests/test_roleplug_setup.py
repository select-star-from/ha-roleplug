"""Tests for installing RolePlug and for the virtual switches living inside it.

Installing RolePlug only installs it: no switch is created and no form is forced
on you. Each virtual switch is added afterwards from RolePlug's page, gets its
own device, and takes its device and entities with it when it is deleted.
"""

from types import MappingProxyType

import pytest
from homeassistant import config_entries
from homeassistant.config_entries import ConfigSubentry
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import area_registry, device_registry, entity_registry
from pytest_homeassistant.common import MockConfigEntry

from custom_components.roleplug.config_flow import ENTRY_MINOR_VERSION, ENTRY_VERSION
from custom_components.roleplug.device import (
    current_area_of_device,
    move_device_to_area,
)
from custom_components.roleplug.settings_keys import (
    DOMAIN,
    INTEGRATION_TITLE,
    NAME,
    OLD_POWER_MONITORING,
    OLD_POWER_SENSOR,
    PLUGS,
    POWER_SENSORS,
    TRACK_ENERGY,
    TRACK_RUNNING,
    VIRTUAL_SWITCH,
)

from .fake_plugs import PLUG_A, PLUG_B, add_fake_plugs
from .fake_plugs import POWER_SENSOR as FAKE_POWER_SENSOR
from .roleplug_setup import (
    create_switch,
    install_roleplug,
    remove_switch,
    roleplug_entry,
    settings_of,
)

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


BEFORE_RUNNING_AND_ENERGY_WERE_SPLIT = 1
DEHUMIDIFIER = "Dehumidifier"
DEHUMIDIFIER_RUNNING = "binary_sensor.dehumidifier_running"
DEHUMIDIFIER_ENERGY = "sensor.dehumidifier_energy"


async def test_a_switch_saved_with_power_monitoring_keeps_running_and_energy(hass: HomeAssistant):
    """Updating RolePlug converts the old single "power monitoring" choice; nothing to delete or redo."""
    await add_fake_plugs(hass, PLUG_A)
    old_dehumidifier = ConfigSubentry(
        data=MappingProxyType(
            {NAME: DEHUMIDIFIER, PLUGS: [PLUG_A], OLD_POWER_MONITORING: True, OLD_POWER_SENSOR: FAKE_POWER_SENSOR}
        ),
        subentry_type=VIRTUAL_SWITCH,
        title=DEHUMIDIFIER,
        unique_id=None,
    )
    entry = MockConfigEntry(
        domain=DOMAIN,
        title=INTEGRATION_TITLE,
        version=ENTRY_VERSION,
        minor_version=BEFORE_RUNNING_AND_ENERGY_WERE_SPLIT,
        data={},
        subentries_data=[old_dehumidifier.as_dict()],
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    assert entry.minor_version == ENTRY_MINOR_VERSION
    (switch_id,) = entry.subentries
    settings = settings_of(hass, switch_id)
    assert settings[TRACK_RUNNING] is True
    assert settings[TRACK_ENERGY] is True
    assert OLD_POWER_MONITORING not in settings
    assert settings[POWER_SENSORS] == [FAKE_POWER_SENSOR]
    assert hass.states.get(DEHUMIDIFIER_RUNNING) is not None
    assert hass.states.get(DEHUMIDIFIER_ENERGY) is not None


BEFORE_POWER_SENSORS_WERE_LISTED = 2


async def test_a_switch_saved_with_one_power_sensor_keeps_it(hass: HomeAssistant):
    """Updating RolePlug turns the single power sensor into a list of one; nothing to redo."""
    await add_fake_plugs(hass, PLUG_A)
    old_dehumidifier = ConfigSubentry(
        data=MappingProxyType(
            {NAME: DEHUMIDIFIER, PLUGS: [PLUG_A], TRACK_RUNNING: True, TRACK_ENERGY: False,
             OLD_POWER_SENSOR: FAKE_POWER_SENSOR}
        ),
        subentry_type=VIRTUAL_SWITCH,
        title=DEHUMIDIFIER,
        unique_id=None,
    )
    entry = MockConfigEntry(
        domain=DOMAIN,
        title=INTEGRATION_TITLE,
        version=ENTRY_VERSION,
        minor_version=BEFORE_POWER_SENSORS_WERE_LISTED,
        data={},
        subentries_data=[old_dehumidifier.as_dict()],
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    assert entry.minor_version == ENTRY_MINOR_VERSION
    (switch_id,) = entry.subentries
    settings = settings_of(hass, switch_id)
    assert settings[POWER_SENSORS] == [FAKE_POWER_SENSOR]
    assert OLD_POWER_SENSOR not in settings
    assert hass.states.get(DEHUMIDIFIER_RUNNING) is not None


ONE_ENTRY_PER_SWITCH = 1


@pytest.mark.expect_in_log("Delete it, add RolePlug again", "Error migrating entry")
async def test_an_entry_from_the_first_test_version_says_what_to_do(hass: HomeAssistant):
    entry = MockConfigEntry(domain=DOMAIN, title=PORCH, version=ONE_ENTRY_PER_SWITCH, data={})
    entry.add_to_hass(hass)
    assert not await hass.config_entries.async_setup(entry.entry_id)
    assert entry.state is config_entries.ConfigEntryState.MIGRATION_ERROR


async def test_an_area_or_a_switch_that_is_gone_moves_nothing(hass: HomeAssistant):
    """E.g. deleted in another tab, between choosing it and saving."""
    await add_fake_plugs(hass, PLUG_A)
    garden = area_registry.async_get(hass).async_create("Garden")
    porch = await create_switch(hass, PORCH, [PLUG_A])
    entry_id = roleplug_entry(hass).entry_id
    move_device_to_area(hass, entry_id, porch, garden.id)
    move_device_to_area(hass, entry_id, porch, "deleted_area")
    move_device_to_area(hass, entry_id, "deleted_switch", garden.id)
    assert current_area_of_device(hass, entry_id, porch) == garden.id
