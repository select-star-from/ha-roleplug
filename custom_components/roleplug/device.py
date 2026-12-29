"""One Home Assistant device per virtual switch, and its area.

WHAT THIS DOES
    describe_device: the device card (name, maker, model) every entity points at,
    so they all appear together on one device page.
    move_device_to_area: applies the area chosen for the switch, or none.
READS
    The virtual switch.
WRITES
    The device registry (area).
"""

from homeassistant.core import HomeAssistant
from homeassistant.helpers import area_registry, device_registry
from homeassistant.helpers.device_registry import DeviceEntry, DeviceInfo

from .settings_keys import AREA, DOMAIN, SHOW_AS, SHOW_AS_LIGHT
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
