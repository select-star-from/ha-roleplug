"""Binary sensor entity: "Running", when power monitoring is on.

WHAT THIS DOES
    Shows whether the appliance is running, by the rule in power_monitoring.py.
"""

from homeassistant.components.binary_sensor import BinarySensorDeviceClass, BinarySensorEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import VirtualSwitchEntry
from .device import VirtualSwitchEntity
from .device_contents import RUNNING, entities_this_switch_needs
from .virtual_switch import VirtualSwitch


async def async_setup_entry(
    hass: HomeAssistant,
    entry: VirtualSwitchEntry,
    add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Create "Running", if power monitoring is on."""
    virtual_switch = entry.runtime_data
    if RUNNING in entities_this_switch_needs(virtual_switch.settings):
        add_entities([RunningSensor(virtual_switch)])


class RunningSensor(VirtualSwitchEntity, BinarySensorEntity):
    """On while the appliance draws more than the threshold for long enough."""

    _attr_device_class = BinarySensorDeviceClass.RUNNING

    def __init__(self, virtual_switch: VirtualSwitch) -> None:
        super().__init__(virtual_switch, RUNNING)

    @property
    def available(self) -> bool:
        """Unknown power means unknown running: say so rather than guess "no"."""
        return self.virtual_switch.watts is not None

    @property
    def is_on(self) -> bool:
        return self.virtual_switch.running
