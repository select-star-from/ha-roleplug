"""What every entity on a virtual switch's device shares.

WHAT THIS DOES
    VirtualSwitchEntity: the base every entity on the device builds on. It gives
    each one its unique id and device, and refreshes it when the switch changes.
    TheSwitchItself: adds what the on/off entity itself has: the device's name and its icon.
    add_entities_for_each_switch: how every entity file adds its entities, each
    switch's tied to that switch's sub-entry (so deleting the switch deletes them).
READS
    The virtual switch.
WRITES
    Nothing itself: Home Assistant adds the entities it's given.
"""

from collections.abc import Callable, Sequence

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import callback
from homeassistant.helpers.entity import Entity
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .device import describe_device
from .device_contents import unique_id_for
from .settings_keys import ICON
from .virtual_switch import VirtualSwitch


class VirtualSwitchEntity(Entity):
    """Shared by every entity on a virtual switch's device."""

    _attr_has_entity_name = True
    _attr_should_poll = False

    def __init__(self, virtual_switch: VirtualSwitch, entity_key: str) -> None:
        self.virtual_switch = virtual_switch
        self._attr_unique_id = unique_id_for(virtual_switch.switch_id, entity_key)
        self._attr_device_info = describe_device(virtual_switch)
        # The name comes from strings.json ("entity" section), keyed the same as the entity.
        self._attr_translation_key = entity_key

    async def async_added_to_hass(self) -> None:
        """Ask the virtual switch to tell us about changes, and stop when we're removed."""
        await super().async_added_to_hass()
        self.async_on_remove(self.virtual_switch.refresh_me_on_change(self._refresh))

    @callback
    def _refresh(self) -> None:
        self.async_write_ha_state()


class TheSwitchItself(VirtualSwitchEntity):
    """What the virtual switch itself shares, whether shown as a switch or a light: the device's
    name, and the icon chosen in Basics (none chosen: Home Assistant's standard one)."""

    _attr_name = None

    def __init__(self, virtual_switch: VirtualSwitch, entity_key: str) -> None:
        super().__init__(virtual_switch, entity_key)
        self._attr_icon = virtual_switch.settings.get(ICON) or None


def add_entities_for_each_switch(
    entry: ConfigEntry,
    add_entities: AddConfigEntryEntitiesCallback,
    entities_for: Callable[[VirtualSwitch], Sequence[Entity]],
) -> None:
    """Ask entities_for which entities each running switch needs on this platform, and add them
    to that switch's sub-entry."""
    for switch_id, virtual_switch in entry.runtime_data.items():
        entities = entities_for(virtual_switch)
        if entities:
            add_entities(entities, config_subentry_id=switch_id)
