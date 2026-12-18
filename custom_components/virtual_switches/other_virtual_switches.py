"""What the other virtual switches already use, for the forms' guardrails.

WHAT THIS DOES
    Looks through every saved virtual switch except the one being edited and
    collects their names, their plugs, and the entities this integration made
    (so a virtual switch can't be picked as a plug of another one).
READS
    The saved config entries and the entity registry.
WRITES
    Nothing.
"""

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry

from .settings_keys import DOMAIN, NAME, PLUGS


def other_switches(hass: HomeAssistant, except_entry_id: str | None) -> list[ConfigEntry]:
    """Every virtual switch except the one being edited (None while adding a new one)."""
    return [
        entry
        for entry in hass.config_entries.async_entries(DOMAIN)
        if entry.entry_id != except_entry_id
    ]


def name_of(entry: ConfigEntry) -> str:
    return entry.options.get(NAME, entry.title)


def names_of_other_switches(hass: HomeAssistant, except_entry_id: str | None) -> list[str]:
    return [name_of(entry) for entry in other_switches(hass, except_entry_id)]


def plugs_used_by_other_switches(
    hass: HomeAssistant, except_entry_id: str | None
) -> dict[str, str]:
    """{plug entity id: name of the virtual switch using it}."""
    return {
        plug: name_of(entry)
        for entry in other_switches(hass, except_entry_id)
        for plug in entry.options.get(PLUGS, [])
    }


def entities_made_by_virtual_switches(hass: HomeAssistant) -> list[str]:
    """Entity ids this integration created; they're hidden from the plug picker."""
    return [
        registered.entity_id
        for registered in entity_registry.async_get(hass).entities.values()
        if registered.platform == DOMAIN
    ]
