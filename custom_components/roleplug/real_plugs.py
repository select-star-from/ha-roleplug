"""The real plugs a virtual switch controls right now.

WHAT THIS DOES
    plugs_to_switch: looks inside groups, and inside virtual switches, assigned or in a group.
        One that's out of service has nothing inside it, so its plugs are left alone.
    leads_back_to: whether an assigned plug contains the switch it's assigned to. That does
        no harm (look_inside.py), but the page says so, as it's probably a mistake.
READS
    Groups (group_members.py) and the running switches.
WRITES
    Nothing.
"""

from homeassistant.core import HomeAssistant

from .group_members import members_of_group, virtual_switch_behind
from .look_inside import Found, look_inside
from .other_virtual_switches import running_switch_of


def plugs_to_switch(hass: HomeAssistant, assigned: list[str]) -> Found:
    def inside_of(entity_id: str) -> list[str] | None:
        switch_id = virtual_switch_behind(hass, entity_id)
        if switch_id is None:
            return members_of_group(hass, entity_id)
        running = running_switch_of(hass, switch_id)
        return running.assigned if running and running.in_service else []

    return look_inside(assigned, inside_of)


def leads_back_to(hass: HomeAssistant, switch_id: str, assigned_plug: str) -> bool:
    """In or out of service makes no difference here: the loop is there either way."""

    def inside_of(entity_id: str) -> list[str] | None:
        found_id = virtual_switch_behind(hass, entity_id)
        if found_id is None:
            return members_of_group(hass, entity_id)
        running = running_switch_of(hass, found_id)
        return running.assigned if running else []

    looked_inside = look_inside([assigned_plug], inside_of).looked_inside
    return any(virtual_switch_behind(hass, entity_id) == switch_id for entity_id in looked_inside)
