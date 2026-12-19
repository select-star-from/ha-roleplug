"""Start and stop one virtual switch when Home Assistant loads or removes it.

WHAT THIS DOES
    Each virtual switch is one "config entry" (what the Add form saves).
    On start: build the VirtualSwitch, start following its plugs, create its entities,
    tidy away entities a settings change made unnecessary, put a new device in its area.
    On an Edit save: restart that one switch so the new settings take effect.
READS
    The saved settings.
WRITES
    The entity registry (removing leftovers).
"""

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers import entity_registry
from homeassistant.helpers.typing import ConfigType

from .device import put_new_device_in_area
from .device_contents import entities_this_switch_needs, unique_id_for
from .put_in_service_action import register_put_in_service_action
from .settings_keys import DOMAIN
from .virtual_switch import VirtualSwitch

PLATFORMS = [Platform.SWITCH, Platform.LIGHT, Platform.BINARY_SENSOR, Platform.SENSOR]
"""The entity files. Each one creates only the entities this switch needs."""

type VirtualSwitchEntry = ConfigEntry[VirtualSwitch]

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)
"""Set up through the forms only, never in configuration.yaml."""


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Once, when Home Assistant loads the integration: add the "Put in service" action."""
    register_put_in_service_action(hass)
    return True


async def async_setup_entry(hass: HomeAssistant, entry: VirtualSwitchEntry) -> bool:
    """Start one virtual switch."""
    virtual_switch = VirtualSwitch(hass, entry)
    entry.runtime_data = virtual_switch
    entry.async_on_unload(virtual_switch.start())

    remove_entities_no_longer_needed(hass, entry, virtual_switch)
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    put_new_device_in_area(hass, virtual_switch)

    entry.async_on_unload(entry.add_update_listener(restart_after_edit))
    return True


async def async_unload_entry(hass: HomeAssistant, entry: VirtualSwitchEntry) -> bool:
    """Stop one virtual switch (removed, disabled, or about to restart after an edit)."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


async def restart_after_edit(hass: HomeAssistant, entry: VirtualSwitchEntry) -> None:
    """The Edit form saved new settings: restart this switch with them."""
    await hass.config_entries.async_reload(entry.entry_id)


def remove_entities_no_longer_needed(
    hass: HomeAssistant, entry: ConfigEntry, virtual_switch: VirtualSwitch
) -> None:
    """E.g. power monitoring was turned off: remove Running, Power and Energy instead of leaving
    them "unavailable" forever. The switch itself is never removed, so its entity id stays."""
    needed_unique_ids = {
        unique_id_for(entry.entry_id, key)
        for key in entities_this_switch_needs(virtual_switch.settings)
    }
    entities = entity_registry.async_get(hass)
    for registered in entity_registry.async_entries_for_config_entry(entities, entry.entry_id):
        if registered.unique_id not in needed_unique_ids:
            entities.async_remove(registered.entity_id)
