"""The power of the virtual switches in a virtual switch, so a group can have its own total.

WHAT THIS DOES
    power_sensors_to_read: a switch's own power sensors, plus those of every switch in it, at
        any depth, each once. A switch in it that's out of service isn't counted.
    sensors_of_switch: the ones chosen for a switch or, if none are, its plugs' own. So the
        switches in a group needn't track power themselves.
    power_from_switches: the same for a setup that isn't saved yet, and which switches count
        the same electricity, so the Energy dashboard can be told (its Upstream device).
    power_that_counts: the Power entities with this switch in their total, its own first of
        all. Chosen as its sensor, one would add the same watts to itself again and again.
READS
    The running switches, the saved switches, the entity registry, and the plugs' devices.
WRITES
    Nothing.
"""

from typing import Any

from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry

from .assign_choices import saved_tree
from .device_contents import POWER
from .group_members import plugs_for_sharing
from .other_virtual_switches import (
    entity_id_of,
    entity_ids_of_switches,
    running_switch_of,
    saved_switches,
)
from .plug_power_sensors import power_sensors_of_plugs
from .real_plugs import switches_inside
from .settings_keys import (
    DOMAIN,
    PLUGS,
    POWER_SENSORS,
    TRACK_ENERGY,
    VIRTUAL_SWITCHES,
)
from .switch_tree import everyone_reached, groups_above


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
    left_out = counted_already
    if switch_id and any(made_by_roleplug(hass, sensor) for sensor in sensors):
        left_out |= set(power_that_counts(hass, switch_id))
    return [sensor for sensor in dict.fromkeys(sensors) if sensor not in left_out]


def made_by_roleplug(hass: HomeAssistant, entity_id: str) -> bool:
    registered = entity_registry.async_get(hass).async_get(entity_id)
    return registered is not None and registered.platform == DOMAIN


def power_that_counts(hass: HomeAssistant, switch_id: str) -> list[str]:
    """In alphabetical order. A switch counts another if that's in it, or if its Power was chosen as a sensor."""
    power_of = {
        saved.subentry_id: entity_id
        for saved in saved_switches(hass)
        if (entity_id := entity_id_of(hass, saved.subentry_id, POWER, Platform.SENSOR))
    }
    chosen = {saved.subentry_id: saved.data.get(POWER_SENSORS) or [] for saved in saved_switches(hass)}
    inside = {
        saved.subentry_id: switches_inside(
            hass,
            [*saved.data.get(PLUGS, []), *entity_ids_of_switches(hass, saved.data.get(VIRTUAL_SWITCHES, []))],
            only_in_service=False,
        )
        for saved in saved_switches(hass)
    }

    def those_counting(counted: str) -> list[str]:
        return [
            other
            for other in inside
            if counted in inside[other]
            or any(power_of.get(counted) in chosen.get(each, []) for each in (other, *inside[other]))
        ]

    counting = {switch_id, *everyone_reached(switch_id, those_counting)}
    return sorted(power_of[each] for each in counting if each in power_of)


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
        "counts_this_one": power_that_counts(hass, switch_id) if switch_id else [],
    }


def names_tracking_energy(hass: HomeAssistant, switch_ids: list[str]) -> list[str]:
    running = [running_switch_of(hass, switch_id) for switch_id in switch_ids]
    return [each.name for each in running if each and each.settings[TRACK_ENERGY]]
