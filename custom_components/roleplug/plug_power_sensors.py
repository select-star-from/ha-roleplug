"""Find the power sensors that belong to the plugs.

WHAT THIS DOES
    A smart plug that measures power usually shows up in Home Assistant as one
    device holding the switch and a power sensor. Given the plugs, this finds
    those sensors, so the forms and the RolePlug page can offer the right ones
    instead of every power sensor in the house.
READS
    The entity registry (which device each plug is on, and what else is on it).
WRITES
    Nothing.
"""

from homeassistant.components.sensor import SensorDeviceClass
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry

from .settings_keys import DOMAIN, POWER_SENSORS

SENSOR_DOMAIN = "sensor"


def power_sensors_of_plugs(hass: HomeAssistant, plugs: list[str]) -> list[str]:
    """Power sensors on the same device as these plugs, in plug order. Empty if none report power."""
    entities = entity_registry.async_get(hass)
    found: list[str] = []
    for plug in plugs:
        registered_plug = entities.async_get(plug)
        if registered_plug is None or registered_plug.device_id is None:
            continue
        for neighbour in entity_registry.async_entries_for_device(entities, registered_plug.device_id):
            if is_power_sensor(neighbour) and neighbour.entity_id not in found:
                found.append(neighbour.entity_id)
    return found


def suggested_power_sensors(hass: HomeAssistant, plugs: list[str]) -> dict[str, list[str]]:
    """Pre-fill for the forms: every plug's own power sensor, or nothing if none has one."""
    found = power_sensors_of_plugs(hass, plugs)
    return {POWER_SENSORS: found} if found else {}


def is_power_sensor(registered: entity_registry.RegistryEntry) -> bool:
    """A sensor reporting watts. RolePlug's own Power sensors don't count."""
    device_class = registered.device_class or registered.original_device_class
    return (
        registered.domain == SENSOR_DOMAIN
        and device_class == SensorDeviceClass.POWER
        and registered.platform != DOMAIN
    )
