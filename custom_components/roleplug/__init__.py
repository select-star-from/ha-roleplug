"""Start and stop RolePlug's virtual switches when Home Assistant loads or removes them.

WHAT THIS DOES
    RolePlug is one config entry; each virtual switch is a sub-entry of it.
    On start: build a VirtualSwitch for each sub-entry, start following its plugs,
    create its entities, tidy away entities a settings change made unnecessary,
    and put each new device in its area. Add the RolePlug page to the sidebar.
    Load which plugs are assignable; forget them if RolePlug is removed.
    When a switch is added, edited or deleted: restart them all with the new settings.
    Watch for plugs that stay offline (offline_watch.py).
    In service and the other remembered switches come back the way they were.
READS
    The saved switches.
WRITES
    The entity registry (removing leftovers).
"""

import logging

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers import entity_registry
from homeassistant.helpers.storage import Store
from homeassistant.helpers.typing import ConfigType

from .config_flow import ENTRY_MINOR_VERSION, ENTRY_VERSION
from .device import put_new_device_in_area
from .device_contents import unique_id_for
from .moved_automations import load_moved_automations, moved_automations
from .offline_watch import load_offline_watch, offline_watch
from .panel import add_panel, remove_panel, serve_panel_files
from .panel_api import register_panel_api
from .plug_choices import load_plug_choices, plug_choices
from .put_in_service_action import register_put_in_service_action
from .season_watch import changes_made, follow_season_dates, load_changes_made
from .settings_keys import DOMAIN, VIRTUAL_SWITCH
from .settings_upgrades import upgrade_settings
from .virtual_switch import VirtualSwitch

PLATFORMS = [Platform.SWITCH, Platform.LIGHT, Platform.BINARY_SENSOR, Platform.SENSOR]
"""The entity files. Each one creates only the entities each switch needs."""

type RunningSwitches = dict[str, VirtualSwitch]
"""Every running virtual switch, by its id (its sub-entry id)."""
type RolePlugEntry = ConfigEntry[RunningSwitches]

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)
"""Set up through the forms only, never in configuration.yaml."""

OLD_ONE_ENTRY_PER_SWITCH_MESSAGE = (
    "This RolePlug entry was made by an earlier test version, which saved one entry per "
    "switch. Delete it, add RolePlug again, then create your switches with Create virtual switch."
)

OLD_SCHEDULES_FILE = f"{DOMAIN}.schedules"
OLD_SCHEDULES_VERSION = 1
"""0.5.0 kept answers about pausing here. Nothing uses them any more, so the file is cleaned up."""

_LOGGER = logging.getLogger(__name__)


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Once, when Home Assistant loads the integration: add the "Put in service" action,
    and what the sidebar page needs (its files and its commands)."""
    register_put_in_service_action(hass)
    register_panel_api(hass)
    await load_plug_choices(hass)
    await load_changes_made(hass)
    await load_offline_watch(hass)
    await load_moved_automations(hass)
    await Store(hass, OLD_SCHEDULES_VERSION, OLD_SCHEDULES_FILE).async_remove()
    await serve_panel_files(hass)
    return True


async def async_migrate_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Bring an older RolePlug entry up to date, once, before it starts.

    Version 1 (one entry per switch) can't be carried over; say what to do instead.
    Minor versions only change how a switch's settings are saved: convert each switch."""
    if entry.version < ENTRY_VERSION:
        _LOGGER.error(OLD_ONE_ENTRY_PER_SWITCH_MESSAGE)
        return False
    if entry.minor_version < ENTRY_MINOR_VERSION:
        for saved in list(entry.subentries.values()):
            hass.config_entries.async_update_subentry(
                entry, saved, data=upgrade_settings(dict(saved.data))
            )
        hass.config_entries.async_update_entry(entry, minor_version=ENTRY_MINOR_VERSION)
    return True


async def async_setup_entry(hass: HomeAssistant, entry: RolePlugEntry) -> bool:
    """Start every virtual switch.

    Each one is added to runtime_data as soon as it's built, so the next one can
    see which plugs are already in service."""
    entry.runtime_data = {}
    for saved in entry.subentries.values():
        if saved.subentry_type != VIRTUAL_SWITCH:
            continue
        virtual_switch = VirtualSwitch(hass, entry.entry_id, saved)
        entry.runtime_data[saved.subentry_id] = virtual_switch
        entry.async_on_unload(virtual_switch.start())

    remove_entities_no_longer_needed(hass, entry)
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    for virtual_switch in entry.runtime_data.values():
        put_new_device_in_area(hass, virtual_switch)
    # After the platforms: each In service switch has restored itself by now.
    entry.async_on_unload(await follow_season_dates(hass, list(entry.runtime_data.values())))
    entry.async_on_unload(offline_watch(hass).start())
    await add_panel(hass)

    entry.async_on_unload(entry.add_update_listener(restart_after_change))
    return True


async def async_unload_entry(hass: HomeAssistant, entry: RolePlugEntry) -> bool:
    """Stop every virtual switch (RolePlug removed, disabled, or about to restart after a change).
    The page stays during a restart: without it, Home Assistant sends whoever is looking at it
    to their dashboard."""
    if entry.disabled_by:
        remove_panel(hass)
        offline_watch(hass).clear()
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


async def async_remove_entry(hass: HomeAssistant, entry: RolePlugEntry) -> None:
    """RolePlug was deleted: take away its page, and delete its own files too."""
    remove_panel(hass)
    await plug_choices(hass).forget()
    await changes_made(hass).forget()
    await offline_watch(hass).forget()
    await moved_automations(hass).forget_everything()


async def restart_after_change(hass: HomeAssistant, entry: RolePlugEntry) -> None:
    """A switch was added, edited or deleted: restart with the new settings."""
    await hass.config_entries.async_reload(entry.entry_id)


def remove_entities_no_longer_needed(hass: HomeAssistant, entry: RolePlugEntry) -> None:
    """E.g. power monitoring was turned off: remove Running, Power and Energy instead of leaving
    them "unavailable" forever. A switch itself is never removed this way, so its entity id stays.
    (Deleting a whole switch is done by Home Assistant, which removes its device and entities.)"""
    needed_unique_ids = {
        unique_id_for(switch_id, key)
        for switch_id, virtual_switch in entry.runtime_data.items()
        for key in virtual_switch.entities_needed
    }
    entities = entity_registry.async_get(hass)
    for registered in entity_registry.async_entries_for_config_entry(entities, entry.entry_id):
        if registered.unique_id not in needed_unique_ids:
            entities.async_remove(registered.entity_id)
