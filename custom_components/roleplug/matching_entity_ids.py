"""Entity ids that match a virtual switch's name, after it was renamed.

WHAT THIS DOES
    Home Assistant makes the entity ids when a switch is added and never changes them itself, so
    after a rename "Garden Pump" is still switch.pump. For the page: lists the ids that would
    be different if the switch were added now, and changes them when asked.
    Home Assistant's own suggestion isn't used: it puts the area in front, which a switch
    that was just added doesn't have, so it would differ for every switch in an area.
READS
    The entity registry.
WRITES
    The entity ids, in the entity registry. Home Assistant moves their history along, but not
    the automations, dashboards and so on that use them.
"""

from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry

from .device_contents import ENTITY_PLATFORM_OF, THE_SWITCH, platform_of_the_switch
from .other_virtual_switches import (
    entity_id_of,
    name_of,
    roleplug_entries,
    saved_switches,
)


async def wait_until_restarted(hass: HomeAssistant) -> None:
    """Saving a switch restarts RolePlug. Entity ids are changed after that, not in the middle of it."""
    for roleplug in roleplug_entries(hass):
        async with roleplug.setup_lock:
            pass


def entity_ids_to_change(hass: HomeAssistant, switch_id: str) -> dict[str, str]:
    """{entity id now: the one that matches the name}, the switch itself first. Empty when all match."""
    registry = entity_registry.async_get(hass)
    changes: dict[str, str] = {}
    for saved in saved_switches(hass):
        if saved.subentry_id != switch_id:
            continue
        for key, platform in {THE_SWITCH: platform_of_the_switch(saved.data), **ENTITY_PLATFORM_OF}.items():
            entity_id = entity_id_of(hass, switch_id, key, platform)
            registered = registry.async_get(entity_id) if entity_id else None
            if registered is None:
                continue
            name = " ".join(filter(None, (name_of(saved), registered.object_id_base)))
            matching = registry.async_get_available_entity_id(platform, name, current_entity_id=entity_id)
            if matching != entity_id:
                changes[entity_id] = matching
    return changes


def change_entity_ids(hass: HomeAssistant, switch_id: str) -> None:
    registry = entity_registry.async_get(hass)
    for entity_id, matching in entity_ids_to_change(hass, switch_id).items():
        registry.async_update_entity(entity_id, new_entity_id=matching)
