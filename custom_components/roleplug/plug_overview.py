"""The Plugs tab: every plug from its own side.

WHAT THIS DOES
    For each plug: its name, its device (for the link to the device page), whether
    it's assignable, the virtual switches it's assigned to, and the automations and
    scripts that switch it directly. Those go around its virtual switches, so
    In service doesn't stop them.
    Every plug is listed (plug_choices.py says what counts), plus any assigned plug
    that no longer exists, so a switch's missing plug still shows somewhere.
READS
    The saved switches, the entity registry, the plugs' states, automations and scripts.
WRITES
    Nothing.
"""

from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry

from .device_contents import IN_SERVICE
from .other_virtual_switches import entity_id_of, name_of, saved_switches
from .plug_choices import every_plug, name_of_plug, unassignable_plugs
from .settings_keys import ICON, PLUGS, SHOW_AS, SHOW_AS_SWITCH
from .switch_usage import automations_and_scripts_using


def describe_every_plug(hass: HomeAssistant) -> list[dict[str, Any]]:
    """Sorted by name."""
    owners = switches_of_each_plug(hass)
    plugs = set(every_plug(hass)) | set(owners)
    unassignable = unassignable_plugs(hass)
    entities = entity_registry.async_get(hass)
    described = [
        {
            "entity_id": plug,
            "name": name_of_plug(hass, plug),
            "device_id": registered.device_id if (registered := entities.async_get(plug)) else None,
            "assignable": plug not in unassignable,
            "switches": owners.get(plug, []),
            "used_by": automations_and_scripts_using(hass, plug),
        }
        for plug in plugs
    ]
    return sorted(described, key=lambda plug: plug["name"].casefold())


def switches_of_each_plug(hass: HomeAssistant) -> dict[str, list[dict[str, Any]]]:
    """{plug: the virtual switches it's assigned to}, each sorted by name."""
    owners: dict[str, list[dict[str, Any]]] = {}
    for saved in sorted(saved_switches(hass), key=lambda saved: name_of(saved).casefold()):
        owner = {
            "id": saved.subentry_id,
            "name": name_of(saved),
            "icon": saved.data.get(ICON),
            "show_as": saved.data.get(SHOW_AS, SHOW_AS_SWITCH),
            "in_service_entity_id": entity_id_of(hass, saved.subentry_id, IN_SERVICE, SHOW_AS_SWITCH),
        }
        for plug in saved.data.get(PLUGS, []):
            owners.setdefault(plug, []).append(owner)
    return owners
