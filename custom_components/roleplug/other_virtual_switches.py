"""What the other virtual switches already use, for the forms' guardrails.

WHAT THIS DOES
    Looks through every saved virtual switch (the sub-entries of the RolePlug entry)
    except the one being edited, and collects their names, their plugs, whether
    they're in service, and the entities this integration made (so a virtual switch
    can't be picked as a plug of another one). Also finds a switch's entities by id.
READS
    The saved RolePlug entry, the running switches, and the entity registry.
WRITES
    Nothing.
"""

from typing import TYPE_CHECKING

from homeassistant.config_entries import ConfigEntry, ConfigSubentry
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry

from .device_contents import THE_SWITCH, platform_of_the_switch, unique_id_for
from .group_members import plugs_for_sharing
from .plug_sharing import OtherSwitch
from .settings_keys import DOMAIN, NAME, PLUGS, VIRTUAL_SWITCH

if TYPE_CHECKING:
    from .virtual_switch import VirtualSwitch


def roleplug_entries(hass: HomeAssistant) -> list[ConfigEntry]:
    """The RolePlug entry (there is only ever one, but a list is simplest to loop over)."""
    return hass.config_entries.async_entries(DOMAIN)


def saved_switches(hass: HomeAssistant) -> list[ConfigSubentry]:
    """Every virtual switch, as saved."""
    return [
        subentry
        for entry in roleplug_entries(hass)
        for subentry in entry.subentries.values()
        if subentry.subentry_type == VIRTUAL_SWITCH
    ]


def other_switches(hass: HomeAssistant, except_switch_id: str | None) -> list[ConfigSubentry]:
    """Every virtual switch except the one being edited (None while adding a new one)."""
    return [saved for saved in saved_switches(hass) if saved.subentry_id != except_switch_id]


def name_of(saved: ConfigSubentry) -> str:
    name: str = saved.data.get(NAME, saved.title)
    return name


def names_of_other_switches(hass: HomeAssistant, except_switch_id: str | None) -> list[str]:
    return [name_of(saved) for saved in other_switches(hass, except_switch_id)]


def running_switch_of(hass: HomeAssistant, switch_id: str) -> VirtualSwitch | None:
    """The running VirtualSwitch with this id, or None if it isn't running
    (RolePlug disabled or failed to start, or the switch is starting right now)."""
    for entry in roleplug_entries(hass):
        running_switches: dict[str, VirtualSwitch] = getattr(entry, "runtime_data", None) or {}
        if switch_id in running_switches:
            return running_switches[switch_id]
    return None


def running_switches(hass: HomeAssistant) -> dict[str, VirtualSwitch]:
    """{switch id: VirtualSwitch}, for every running one."""
    return {
        switch_id: running
        for entry in roleplug_entries(hass)
        for switch_id, running in (getattr(entry, "runtime_data", None) or {}).items()
    }


def summaries_of_other_switches(
    hass: HomeAssistant, except_switch_id: str | None
) -> list[OtherSwitch]:
    """Name, plugs and in-service state of every other virtual switch, for plug_sharing.py.
    The plugs are the real ones, inside any group too (group_members.py): compare them with
    plugs_for_sharing of your own.
    A switch that isn't running counts as out of service."""
    summaries = []
    for saved in other_switches(hass, except_switch_id):
        running = running_switch_of(hass, saved.subentry_id)
        summaries.append(
            OtherSwitch(
                switch_id=saved.subentry_id,
                name=name_of(saved),
                plugs=plugs_for_sharing(hass, saved.data.get(PLUGS, [])),
                in_service=bool(running and running.in_service),
            )
        )
    return summaries


def entity_id_of(hass: HomeAssistant, switch_id: str, entity_key: str, platform: str) -> str | None:
    """Looked up, not worked out from the name: the entity id may have been changed by hand."""
    return entity_registry.async_get(hass).async_get_entity_id(platform, DOMAIN, unique_id_for(switch_id, entity_key))


def entity_ids_of_switches(hass: HomeAssistant, switch_ids: list[str]) -> list[str]:
    """The switches' own entities, in the same order. A deleted switch is left out."""
    saved_by_id = {saved.subentry_id: saved for saved in saved_switches(hass)}
    return [
        entity_id
        for switch_id in switch_ids
        if (saved := saved_by_id.get(switch_id))
        and (entity_id := entity_id_of(hass, switch_id, THE_SWITCH, platform_of_the_switch(saved.data)))
    ]


def entities_made_by_virtual_switches(hass: HomeAssistant) -> list[str]:
    """Entity ids this integration created; they're hidden from the plug picker."""
    return [
        registered.entity_id
        for registered in entity_registry.async_get(hass).entities.values()
        if registered.platform == DOMAIN
    ]
