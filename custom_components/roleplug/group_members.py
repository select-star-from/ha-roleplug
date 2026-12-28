"""What's inside a group, and which plugs that means for sharing.

WHAT THIS DOES
    members_of_group: the members of a Home Assistant group (Settings -> Helpers, or YAML).
        Such a group only passes commands on, so its members can be switched instead.
    members_of_hardware_group: the members of a group the devices know themselves, such as a
        Zigbee group. It gets one command, so everything in it changes together, but the
        plugs in it still count as used.
    plugs_for_sharing: every plug a switch uses, for "only one in service" (plug_sharing.py).
        Another virtual switch in a group isn't looked inside here: controlling it isn't
        fighting it over its plugs.
    Some groups don't say what's in them (some Philips Hue rooms): they count as one plug.
READS
    The entities' states, the entity registry, and a group's saved settings: an offline
    group, or one that hasn't loaded yet, doesn't show its members in its state.
WRITES
    Nothing.
"""

from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry

from .device_contents import THE_SWITCH, unique_id_for
from .look_inside import look_inside
from .settings_keys import DOMAIN

GROUP_INTEGRATION = "group"
MEMBERS = "entity_id"
"""The attribute a Home Assistant group lists its members in."""
HARDWARE_MEMBERS = "group_entities"
"""The same, for a group the devices know themselves."""
SAVED_MEMBERS = "entities"
"""The group's setting. It may hold registry ids instead of entity ids, so each is looked up."""


def members_in_state(hass: HomeAssistant, entity_id: str, attribute: str) -> list[str] | None:
    state = hass.states.get(entity_id)
    members = state.attributes.get(attribute) if state else None
    return list(members) if isinstance(members, list | tuple) else None


def members_of_group(hass: HomeAssistant, entity_id: str) -> list[str] | None:
    """None if it isn't a Home Assistant group. Only the group integration's own entities count:
    others use the same attribute for something else. A YAML group may not be registered at all."""
    entities = entity_registry.async_get(hass)
    registered = entities.async_get(entity_id)
    if registered and registered.platform != GROUP_INTEGRATION:
        return None
    members = members_in_state(hass, entity_id, MEMBERS)
    if members is not None or registered is None or registered.config_entry_id is None:
        return members
    group = hass.config_entries.async_get_entry(registered.config_entry_id)
    saved = group.options.get(SAVED_MEMBERS) if group else None
    if saved is None:
        return None
    return [found for member in saved if (found := entity_registry.async_resolve_entity_id(entities, member))]


def members_of_hardware_group(hass: HomeAssistant, entity_id: str) -> list[str] | None:
    return members_in_state(hass, entity_id, HARDWARE_MEMBERS)


def is_group(hass: HomeAssistant, entity_id: str) -> bool:
    """A group whose members are switched one by one, so "any" or "all" matters."""
    return members_of_group(hass, entity_id) is not None


def virtual_switch_behind(hass: HomeAssistant, entity_id: str) -> str | None:
    """The switch id if this is a virtual switch itself (not its In service or other switches)."""
    registered = entity_registry.async_get(hass).async_get(entity_id)
    if registered is None or registered.platform != DOMAIN or registered.config_subentry_id is None:
        return None
    is_the_switch = registered.unique_id == unique_id_for(registered.config_subentry_id, THE_SWITCH)
    return registered.config_subentry_id if is_the_switch else None


def plugs_for_sharing(hass: HomeAssistant, assigned: list[str]) -> list[str]:
    """Every real plug, and every hardware group: two switches may share the group itself."""

    def inside_of(entity_id: str) -> list[str] | None:
        if virtual_switch_behind(hass, entity_id):
            return []
        members = members_of_group(hass, entity_id)
        return members_of_hardware_group(hass, entity_id) if members is None else members

    found = look_inside(assigned, inside_of)
    hardware_groups = [e for e in found.looked_inside if members_of_hardware_group(hass, e) is not None]
    return found.real_plugs + [group for group in hardware_groups if group not in found.real_plugs]
