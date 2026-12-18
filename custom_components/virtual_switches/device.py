"""One Home Assistant device per virtual switch, and what every entity on it shares.

WHAT THIS DOES
    describe_device: the device card (name, maker, model) every entity points at,
    so they all appear together on one device page.
    put_device_in_area: applies the area chosen in the form.
    VirtualSwitchEntity: the base every entity on the device builds on. It gives
    each one its unique id and device, and refreshes it when the switch changes.
READS
    The virtual switch.
WRITES
    The device registry (area).
"""

from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import area_registry, device_registry
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity import Entity

from .device_contents import unique_id_for
from .settings_keys import AREA, DOMAIN, SHOW_AS, SHOW_AS_LIGHT
from .virtual_switch import VirtualSwitch

MAKER = "Virtual switches"
MODEL_SWITCH = "Virtual switch"
MODEL_LIGHT = "Virtual light"


def describe_device(virtual_switch: VirtualSwitch) -> DeviceInfo:
    """What the device page shows. The identifier ties every entity to the same device."""
    shown_as_light = virtual_switch.settings.get(SHOW_AS) == SHOW_AS_LIGHT
    return DeviceInfo(
        identifiers={(DOMAIN, virtual_switch.entry_id)},
        name=virtual_switch.name,
        manufacturer=MAKER,
        model=MODEL_LIGHT if shown_as_light else MODEL_SWITCH,
    )


def find_device_id(hass: HomeAssistant, entry_id: str) -> str | None:
    """The device registry's id for this virtual switch's device, once it exists."""
    device = device_registry.async_get(hass).async_get_device_by_identifier((DOMAIN, entry_id), entry_id)
    return device.id if device else None


def current_area_of_device(hass: HomeAssistant, entry_id: str) -> str | None:
    """The area the device is in now (it may have been changed on the device page)."""
    device = device_registry.async_get(hass).async_get_device_by_identifier((DOMAIN, entry_id), entry_id)
    return device.area_id if device else None


def move_device_to_area(hass: HomeAssistant, entry_id: str, area_id: str | None) -> None:
    """Put the device in the given area, if that area exists."""
    device_id = find_device_id(hass, entry_id)
    if device_id is None or not area_id:
        return
    if area_registry.async_get(hass).async_get_area(area_id) is None:
        return
    device_registry.async_get(hass).async_update_device(device_id, area_id=area_id)


def put_new_device_in_area(hass: HomeAssistant, virtual_switch: VirtualSwitch) -> None:
    """Give a device with no area yet the area chosen in the form.

    A device that already has an area keeps it: if it was moved on the device
    page, that move wins. The Edit form moves it directly when its area changes.
    """
    if current_area_of_device(hass, virtual_switch.entry_id) is None:
        move_device_to_area(hass, virtual_switch.entry_id, virtual_switch.settings.get(AREA))


class VirtualSwitchEntity(Entity):
    """Shared by every entity on a virtual switch's device."""

    _attr_has_entity_name = True
    _attr_should_poll = False

    def __init__(self, virtual_switch: VirtualSwitch, entity_key: str) -> None:
        self.virtual_switch = virtual_switch
        self._attr_unique_id = unique_id_for(virtual_switch.entry_id, entity_key)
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
