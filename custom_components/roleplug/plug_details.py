"""What kind of plug it is: who made it, the model, how it's connected, whether it measures power.

WHAT THIS DOES
    Gathers what Home Assistant knows about a plug's device, to help tell plugs apart and
    find a free one that suits the job. Anything it doesn't know is None.
    When the protocol can't be told (plug_protocol.py), the name of the plug's integration
    stands in for it, such as "Shelly".
    An outlet of a power strip can be a child device, which has no maker, model or addresses
    of its own. Those come from the strip, its parent device.
READS
    The entity and device registries, and the names of the integrations in use.
WRITES
    Nothing.
"""

from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry, entity_registry
from homeassistant.helpers.device_registry import ChildDeviceEntry, DeviceEntry
from homeassistant.loader import IntegrationNotLoaded, async_get_loaded_integration

from .plug_power_sensors import device_measures_power
from .plug_protocol import protocol_of


def describe_plug(hass: HomeAssistant, plug: str) -> dict[str, Any]:
    registered = entity_registry.async_get(hass).async_get(plug)
    device_id = registered.device_id if registered else None
    device = hardware_of(hass, device_id) if device_id else None
    protocol = None
    if registered and device:
        address_kinds = {kind for kind, _address in device.connections}
        device_ids = {str(identifier[1]) for identifier in device.identifiers}
        protocol = protocol_of(registered.platform, address_kinds, device_ids) or name_of_integration(hass, registered.platform)
    return {
        "device_id": device_id,
        "manufacturer": device.manufacturer if device else None,
        "model": device.model if device else None,
        "model_id": device.model_id if device else None,
        "protocol": protocol,
        "measures_power": device_measures_power(hass, plug),
    }


def hardware_of(hass: HomeAssistant, device_id: str) -> DeviceEntry | None:
    """The device itself, or the one it's a part of."""
    devices = device_registry.async_get(hass)
    device = devices.async_get(device_id)
    if isinstance(device, ChildDeviceEntry):
        return devices.async_get(device.parent_device_id, include_child_devices=False)
    return device


def name_of_integration(hass: HomeAssistant, integration: str) -> str | None:
    try:
        return async_get_loaded_integration(hass, integration).name
    except IntegrationNotLoaded:
        return None
