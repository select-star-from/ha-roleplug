"""What the Energy dashboard counts twice, for the RolePlug page.

WHAT THIS DOES
    Looks up which virtual switches' Energy, and which plugs' own energy sensors, were added to the
    Energy dashboard as devices, and what each of them counts. counted_twice.py finds the pairs.
    A plug's own sensor is left out if nothing says which outlet of a power strip it belongs to:
    better no warning than a wrong one.
READS
    The Energy dashboard's settings, the running switches, the entity registry.
WRITES
    Nothing: the settings of the Energy dashboard are for people to change.
"""

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, Final

from homeassistant.const import Platform
from homeassistant.core import HomeAssistant

from .counted_twice import Counter, find_counted_twice
from .device_contents import ENERGY
from .group_power import sensors_of_switch
from .other_virtual_switches import entity_id_of, running_switches
from .plug_power_sensors import power_sensors_beside_energy_sensor
from .virtual_switch import VirtualSwitch

if TYPE_CHECKING:
    from homeassistant.components.energy.data import DeviceConsumption

ENERGY_INTEGRATION = "energy"
STATISTIC: Final = "stat_consumption"
UPSTREAM: Final = "included_in_stat"
CUSTOM_NAME: Final = "name"

DEVICES = "devices"
"""Home Assistant 2027.1 and newer: one list, where each device says what it uses."""
RESOURCE = "resource"
ELECTRICITY = "electricity"
ELECTRICAL_DEVICES = "device_consumption"
"""Up to Home Assistant 2026.12: a list of only these. Gas and water have their own."""


async def devices_in_energy_dashboard(hass: HomeAssistant) -> list[DeviceConsumption]:
    """Only those that use electricity. Empty if this Home Assistant has no Energy dashboard, or it isn't set up."""
    if ENERGY_INTEGRATION not in hass.config.components:
        return []
    # Imported here: it loads the recorder too, which not every Home Assistant has.
    from homeassistant.components.energy.data import async_get_manager

    manager = await async_get_manager(hass)
    if not manager.data:
        return []
    saved: Mapping[str, Any] = manager.data
    if DEVICES in saved:
        return [device for device in saved[DEVICES] if device[RESOURCE] == ELECTRICITY]
    return list(saved[ELECTRICAL_DEVICES])


async def energy_counted_twice(hass: HomeAssistant) -> list[dict[str, Any]]:
    """[{way_out, first, second (as people see them), switch_ids (on whose pages to say it)}]"""
    devices = await devices_in_energy_dashboard(hass)
    switches = {
        entity_id_of(hass, each.switch_id, ENERGY, Platform.SENSOR): each for each in running_switches(hass).values()
    }
    counters = []
    for statistic in dict.fromkeys(device[STATISTIC] for device in devices):
        if statistic in switches:
            counters.append(what_a_switch_counts(hass, statistic, switches[statistic]))
        elif sensors := power_sensors_beside_energy_sensor(hass, statistic):
            counters.append(Counter(statistic, None, frozenset((None, sensor) for sensor in sensors)))

    custom_names = {device[STATISTIC]: device.get(CUSTOM_NAME) for device in devices}

    def name_of(counter: Counter) -> str:
        if counter.statistic in switches:
            return switches[counter.statistic].name
        state = hass.states.get(counter.statistic)
        return custom_names[counter.statistic] or (state.name if state else counter.statistic)

    upstream_of = {device[STATISTIC]: device[UPSTREAM] for device in devices if device.get(UPSTREAM)}
    return [
        {
            "way_out": found.way_out,
            "first": name_of(found.first),
            "second": name_of(found.second),
            "switch_ids": [each.switch_id for each in (found.first, found.second) if each.switch_id],
        }
        for found in find_counted_twice(counters, upstream_of)
    ]


def what_a_switch_counts(hass: HomeAssistant, statistic: str, virtual_switch: VirtualSwitch) -> Counter:
    """Those out of service too: they'd count the same energy again once they're back."""
    inside = [each.switch_id for each in virtual_switch.switches_in_it]
    counts = {
        (switch_id, sensor)
        for switch_id in (virtual_switch.switch_id, *inside)
        for sensor in sensors_of_switch(hass, switch_id)
    }
    return Counter(statistic, virtual_switch.switch_id, frozenset(counts), frozenset(inside))
