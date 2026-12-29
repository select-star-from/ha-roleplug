"""One Home Assistant device per virtual switch, and what every entity on it shares.

WHAT THIS DOES
    describe_device: the device card (name, maker, model) every entity points at,
    so they all appear together on one device page.
    move_device_to_area: applies the area chosen for the switch, or none.
    VirtualSwitchEntity: the base every entity on the device builds on. It gives
    each one its unique id and device, and refreshes it when the switch changes.
    TheSwitchItself: adds what the on/off entity itself has: the device's name and its icon.
    add_entities_for_each_switch: how every entity file adds its entities, each
    switch's tied to that switch's sub-entry (so deleting the switch deletes them).
READS
    The virtual switch.
WRITES
    The device registry (area).
"""

from collections.abc import Callable

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import area_registry, device_registry
from homeassistant.helpers.device_registry import DeviceEntry, DeviceInfo
from homeassistant.helpers.entity import Entity
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .device_contents import unique_id_for
from .settings_keys import AREA, DOMAIN, ICON, SHOW_AS, SHOW_AS_LIGHT
from .virtual_switch import VirtualSwitch

MAKER = "RolePlug"
MODEL_SWITCH = "Virtual switch"
MODEL_LIGHT = "Virtual light"


def describe_device(virtual_switch: VirtualSwitch) -> DeviceInfo:
    """What the device page shows. The identifier ties every entity to the same device."""
    shown_as_light = virtual_switch.settings.get(SHOW_AS) == SHOW_AS_LIGHT
    return DeviceInfo(
        identifiers={(DOMAIN, virtual_switch.switch_id)},
        name=virtual_switch.name,
        manufacturer=MAKER,
        model=MODEL_LIGHT if shown_as_light else MODEL_SWITCH,
    )


def find_device(hass: HomeAssistant, roleplug_entry_id: str, switch_id: str) -> DeviceEntry | None:
    """This virtual switch's device in the device registry, once it exists."""
    return device_registry.async_get(hass).async_get_device_by_identifier(
        (DOMAIN, switch_id), roleplug_entry_id
    )


def current_area_of_device(hass: HomeAssistant, roleplug_entry_id: str, switch_id: str) -> str | None:
    """The area the device is in now (it may have been changed on the device page)."""
    device = find_device(hass, roleplug_entry_id, switch_id)
    return device.area_id if device else None


def move_device_to_area(
    hass: HomeAssistant, roleplug_entry_id: str, switch_id: str, area_id: str | None
) -> None:
    """Put the device in the given area, if that area exists. None: in no area."""
    device = find_device(hass, roleplug_entry_id, switch_id)
    if device is None:
        return
    if area_id and area_registry.async_get(hass).async_get_area(area_id) is None:
        return
    device_registry.async_get(hass).async_update_device(device.id, area_id=area_id)


def put_new_device_in_area(hass: HomeAssistant, virtual_switch: VirtualSwitch) -> None:
    """Give a device with no area yet the area chosen in the form.

    A device that already has an area keeps it: if it was moved on the device
    page, that move wins. Changing the area later moves it directly (save_switch.py).
    """
    where = (virtual_switch.roleplug_entry_id, virtual_switch.switch_id)
    if current_area_of_device(hass, *where) is None:
        move_device_to_area(hass, *where, virtual_switch.settings.get(AREA))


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
    entities_for: Callable[[VirtualSwitch], list[Entity]],
) -> None:
    """Ask entities_for which entities each running switch needs on this platform, and add them
    to that switch's sub-entry."""
    for switch_id, virtual_switch in entry.runtime_data.items():
        entities = entities_for(virtual_switch)
        if entities:
            add_entities(entities, config_subentry_id=switch_id)
