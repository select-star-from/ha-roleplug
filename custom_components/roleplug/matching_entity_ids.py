"""Change a virtual switch's entity ids: to match its name after a rename, or to one the user types.

WHAT THIS DOES
    Home Assistant makes the entity ids when a switch is added and never changes them itself, so
    after a rename "Garden Pump" is still switch.pump. For the page: which entities there are and
    what a switch added now would be called, then checks and changes them when asked.
    One choice covers them all: "garden_pump" makes switch.garden_pump, and then
    switch.garden_pump_in_service and so on.
    Home Assistant's own suggestion isn't used: it puts the area in front, which a switch
    that was just added doesn't have, so it would differ for every switch in an area.
READS
    The entity registry.
WRITES
    The entity ids, in the entity registry. Home Assistant moves their history along, but not
    the automations, dashboards and so on that use them.
"""

from homeassistant.const import MAX_LENGTH_STATE_ENTITY_ID
from homeassistant.core import HomeAssistant, valid_entity_id
from homeassistant.helpers import entity_registry
from homeassistant.util import slugify

from .device_contents import ENTITY_PLATFORM_OF, THE_SWITCH, platform_of_the_switch
from .other_virtual_switches import (
    entity_id_of,
    name_of,
    roleplug_entries,
    saved_switches,
)

NOT_VALID = "not_valid"
TAKEN = "taken"
TOO_LONG = "too_long"


async def wait_until_restarted(hass: HomeAssistant) -> None:
    """Saving a switch restarts RolePlug. Entity ids are changed after that, not in the middle of it."""
    for roleplug in roleplug_entries(hass):
        async with roleplug.setup_lock:
            pass


def endings_of(hass: HomeAssistant, switch_id: str) -> dict[str, str]:
    """{entity id: what comes after the chosen part}, the switch itself (nothing after it) first:
    {"switch.pump": "", "switch.pump_in_service": "_in_service"}. Empty for a deleted switch."""
    registry = entity_registry.async_get(hass)
    endings: dict[str, str] = {}
    for saved in saved_switches(hass):
        if saved.subentry_id != switch_id:
            continue
        for key, platform in {THE_SWITCH: platform_of_the_switch(saved.data), **ENTITY_PLATFORM_OF}.items():
            entity_id = entity_id_of(hass, switch_id, key, platform)
            registered = registry.async_get(entity_id) if entity_id else None
            if entity_id and registered:
                endings[entity_id] = f"_{slugify(registered.object_id_base)}" if registered.object_id_base else ""
    return endings


def suggested_id(hass: HomeAssistant, switch_id: str) -> str:
    """What a switch added now with this name would get: "garden_pump", or "garden_pump_2" if that's taken."""
    (name,) = [name_of(saved) for saved in saved_switches(hass) if saved.subentry_id == switch_id]
    the_switch = next(iter(endings_of(hass, switch_id)))
    platform, _ = the_switch.split(".")
    free = entity_registry.async_get(hass).async_get_available_entity_id(platform, name, current_entity_id=the_switch)
    return free.split(".")[1]


def change_entity_ids(hass: HomeAssistant, switch_id: str, chosen: str) -> dict[str, str] | None:
    """All of them, or none: answers what's wrong and with which entity id, or None when done."""
    registry = entity_registry.async_get(hass)
    changes = {now: f"{now.split('.')[0]}.{chosen}{ending}" for now, ending in endings_of(hass, switch_id).items()}
    for now, wanted in changes.items():
        if len(wanted) > MAX_LENGTH_STATE_ENTITY_ID:
            return {"problem": TOO_LONG, "entity_id": wanted}
        if not valid_entity_id(wanted):
            return {"problem": NOT_VALID, "entity_id": wanted}
        platform, object_id = wanted.split(".")
        if registry.async_get_available_entity_id(platform, object_id, current_entity_id=now) != wanted:
            return {"problem": TAKEN, "entity_id": wanted}
    for now, wanted in changes.items():
        if now != wanted:
            registry.async_update_entity(now, new_entity_id=wanted)
    return None
