"""The power of the virtual switches in a virtual switch, so a group can have its own total.

WHAT THIS DOES
    power_sensors_to_read: a switch's own power sensors, plus those of every switch in it, at
        any depth, each once. A switch in it that's out of service isn't counted.
    sensors_of_switch: the ones chosen for a switch or, if none are, its plugs' own. So the
        switches in a group needn't track power themselves.
    power_from_switches: the same for a setup that isn't saved yet, and which switches count
        the same electricity, so the Energy dashboard can be told (its Upstream device).
READS
    The running switches, the saved switches, and the plugs' devices.
WRITES
    Nothing.
"""

from typing import Any

from homeassistant.const import Platform
from homeassistant.core import HomeAssistant

from .assign_choices import saved_tree
from .device_contents import POWER
from .group_members import plugs_for_sharing
from .other_virtual_switches import (
    entity_id_of,
    entity_ids_of_switches,
    running_switch_of,
)
from .plug_power_sensors import power_sensors_of_plugs
from .real_plugs import switches_inside
from .settings_keys import TRACK_ENERGY
from .switch_tree import groups_above


def sensors_of_switch(hass: HomeAssistant, switch_id: str) -> list[str]:
    """Without those of the switches in it."""
    running = running_switch_of(hass, switch_id)
    if running is None:
        return []
    return running.power_sensors or power_sensors_of_plugs(hass, plugs_for_sharing(hass, running.plugs))


def power_sensors_to_read(
    hass: HomeAssistant, switch_id: str | None, own_sensors: list[str], assigned: list[str], only_in_service: bool = True
) -> list[str]:
    """switch_id: None while adding a new switch."""
    inside = [each for each in switches_inside(hass, assigned, only_in_service=False) if each != switch_id]
    counted = switches_inside(hass, assigned, only_in_service=True) if only_in_service else inside
    sensors = [*own_sensors]
    for each in inside:
        if each in counted:
            sensors += sensors_of_switch(hass, each)
    # A Power entity of a switch in it, chosen as a sensor, shows watts that are added already.
    counted_already = {entity_id_of(hass, each, POWER, Platform.SENSOR) for each in inside}
    return [sensor for sensor in dict.fromkeys(sensors) if sensor not in counted_already]


def power_from_switches(
    hass: HomeAssistant, switch_id: str | None, plugs: list[str], virtual_switches: list[str]
) -> dict[str, Any]:
    """What the page shows about the switches in this one, as its answers are now."""
    assigned = [*plugs, *entity_ids_of_switches(hass, virtual_switches)]
    inside = [each for each in switches_inside(hass, assigned, only_in_service=False) if each != switch_id]
    tree = saved_tree(hass)
    above = groups_above(tree, switch_id) if switch_id in tree else []
    return {
        "sensors": power_sensors_to_read(hass, switch_id, [], assigned, only_in_service=False),
        "in_service_sensors": power_sensors_to_read(hass, switch_id, [], assigned),
        "energy_inside": names_tracking_energy(hass, inside),
        "energy_above": names_tracking_energy(hass, [each for each in above if each != switch_id]),
    }


def names_tracking_energy(hass: HomeAssistant, switch_ids: list[str]) -> list[str]:
    running = [running_switch_of(hass, switch_id) for switch_id in switch_ids]
    return [each.name for each in running if each and each.settings[TRACK_ENERGY]]
