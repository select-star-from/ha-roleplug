"""Binary sensor entity: "Running", when power monitoring is on.

WHAT THIS DOES
    Shows whether the appliance is running, by the rule in power_monitoring.py.
"""

from homeassistant.components.binary_sensor import BinarySensorDeviceClass, BinarySensorEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import RolePlugEntry
from .device import VirtualSwitchEntity, add_entities_for_each_switch
from .device_contents import RUNNING, entities_this_switch_needs
from .virtual_switch import VirtualSwitch


async def async_setup_entry(
    hass: HomeAssistant,
    entry: RolePlugEntry,
    add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    add_entities_for_each_switch(entry, add_entities, binary_sensor_entities_for)


def binary_sensor_entities_for(virtual_switch: VirtualSwitch) -> list[BinarySensorEntity]:
    """The "Running" sensor, if power monitoring is on."""
    if RUNNING in entities_this_switch_needs(virtual_switch.settings):
        return [RunningSensor(virtual_switch)]
    return []


class RunningSensor(VirtualSwitchEntity, BinarySensorEntity):
    """On while the appliance draws more than the threshold for long enough."""

    _attr_device_class = BinarySensorDeviceClass.RUNNING

    def __init__(self, virtual_switch: VirtualSwitch) -> None:
        super().__init__(virtual_switch, RUNNING)

    @property
    def available(self) -> bool:
        """Unknown power means unknown running: say so rather than guess "no".
        Out of service is unavailable too, like the switch itself. "Off" would look as if the
        appliance had just finished, and set off automations that wait for that."""
        return self.virtual_switch.in_service and self.virtual_switch.watts is not None

    @property
    def is_on(self) -> bool:
        return self.virtual_switch.running
