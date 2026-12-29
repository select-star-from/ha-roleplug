"""The real plugs a virtual switch controls right now.

WHAT THIS DOES
    plugs_to_switch: looks inside groups, and inside virtual switches, assigned or in a group.
        One that's out of service has nothing inside it, so its plugs are left alone.
    switches_inside: the virtual switches found on the way, at any depth.
    every_plug: those plugs and the ones left alone, each once, with the way to it, for the page.
    leads_back_to: whether an assigned plug contains the switch it's assigned to. That does
        no harm (look_inside.py), but the page says so, as it's probably a mistake.
READS
    Groups (group_members.py) and the running switches.
WRITES
    Nothing.
"""

from collections.abc import Callable
from dataclasses import dataclass

from homeassistant.core import HomeAssistant

from .group_members import members_of_group, virtual_switch_behind
from .look_inside import Found, look_inside, ways_to_plugs
from .other_virtual_switches import running_switch_of


@dataclass(frozen=True)
class PlugInside:
    entity_id: str
    through: list[str]
    """The groups and virtual switches on the way to it, outermost first. Empty: assigned directly."""
    in_service: bool
    """False if every way to it leads through a virtual switch that's out of service."""


def how_to_look_inside(hass: HomeAssistant, only_in_service: bool) -> Callable[[str], list[str] | None]:
    def inside_of(entity_id: str) -> list[str] | None:
        switch_id = virtual_switch_behind(hass, entity_id)
        if switch_id is None:
            return members_of_group(hass, entity_id)
        running = running_switch_of(hass, switch_id)
        return running.assigned if running and (running.in_service or not only_in_service) else []

    return inside_of


def look_inside_switches(hass: HomeAssistant, assigned: list[str], only_in_service: bool) -> Found:
    return look_inside(assigned, how_to_look_inside(hass, only_in_service))


def every_plug(hass: HomeAssistant, assigned: list[str]) -> list[PlugInside]:
    """A plug in and out of service by different ways is in service: that's how it's switched now."""
    in_service = ways_to_plugs(assigned, how_to_look_inside(hass, only_in_service=True))
    all_of_them = ways_to_plugs(assigned, how_to_look_inside(hass, only_in_service=False))
    return [PlugInside(plug, in_service.get(plug, way), plug in in_service) for plug, way in all_of_them.items()]


def plugs_to_switch(hass: HomeAssistant, assigned: list[str]) -> Found:
    return look_inside_switches(hass, assigned, only_in_service=True)


def switches_inside(hass: HomeAssistant, assigned: list[str], only_in_service: bool) -> list[str]:
    """Their ids, each once. In service means every switch on the way down to it is too."""
    looked_inside = look_inside_switches(hass, assigned, only_in_service).looked_inside
    found = [switch_id for entity_id in looked_inside if (switch_id := virtual_switch_behind(hass, entity_id))]
    if not only_in_service:
        return found
    return [switch_id for switch_id in found if (running := running_switch_of(hass, switch_id)) and running.in_service]


def leads_back_to(hass: HomeAssistant, switch_id: str, assigned_plug: str) -> bool:
    """In or out of service makes no difference here: the loop is there either way."""
    return switch_id in switches_inside(hass, [assigned_plug], only_in_service=False)
