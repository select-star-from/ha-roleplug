"""Find the power sensors that belong to the plugs.

WHAT THIS DOES
    A smart plug that measures power usually shows up in Home Assistant as one
    device holding the switch and a power sensor. Given the plugs, this finds
    those sensors, so the forms and the RolePlug page can offer the right ones
    instead of every power sensor in the house. For a power strip that's one device,
    only the sensors of the outlet itself (outlet_power.py).
    The other way round too: the power sensors that belong with a plug's own energy sensor.
READS
    The entity registry (which device each plug is on, and what else is on it).
WRITES
    Nothing.
"""

from homeassistant.components.sensor import SensorDeviceClass
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry

from .outlet_power import sensors_of_outlet
from .settings_keys import DOMAIN, POWER_SENSORS

SENSOR_DOMAIN = "sensor"
OUTLET_DOMAINS = ("switch", "light", "fan")
"""What an outlet can show up as."""


def power_sensors_of_plugs(hass: HomeAssistant, plugs: list[str]) -> list[str]:
    """The plugs' own power sensors, in plug order, each once. Empty if none report power."""
    found = [sensor for plug in plugs for sensor in power_sensors_of_plug(hass, plug)]
    return list(dict.fromkeys(found))


def power_sensors_of_plug(hass: HomeAssistant, plug: str) -> list[str]:
    neighbours = entities_on_device_of(hass, plug)
    outlets = {each.entity_id: each.unique_id for each in neighbours if is_outlet(each) or each.entity_id == plug}
    sensors = {each.entity_id: each.unique_id for each in neighbours if is_power_sensor(each) and not each.disabled_by}
    return sensors_of_outlet(plug, outlets, sensors)


def power_sensors_beside_energy_sensor(hass: HomeAssistant, energy_sensor: str) -> list[str]:
    """Those of the same outlet. Empty if it isn't a plug's, or nothing says which outlet it belongs to."""
    neighbours = entities_on_device_of(hass, energy_sensor)
    outlets = {each.entity_id: each.unique_id for each in neighbours if is_outlet(each)}
    energy_sensors = {each.entity_id: each.unique_id for each in neighbours if is_energy_sensor(each)}
    for outlet in outlets:
        if energy_sensor in sensors_of_outlet(outlet, outlets, energy_sensors):
            return power_sensors_of_plug(hass, outlet)
    return []


def device_measures_power(hass: HomeAssistant, plug: str) -> bool:
    """Even if it's a power strip and nothing says which sensor is this outlet's."""
    return any(is_power_sensor(each) and not each.disabled_by for each in entities_on_device_of(hass, plug))


def entities_on_device_of(hass: HomeAssistant, plug: str) -> list[entity_registry.RegistryEntry]:
    """Disabled ones too: a disabled outlet still tells the others apart."""
    entities = entity_registry.async_get(hass)
    registered = entities.async_get(plug)
    if registered is None or registered.device_id is None:
        return []
    return entity_registry.async_entries_for_device(entities, registered.device_id, include_disabled_entities=True)


def suggested_power_sensors(hass: HomeAssistant, plugs: list[str]) -> dict[str, list[str]]:
    """Pre-fill for the forms: every plug's own power sensor, or nothing if none has one."""
    found = power_sensors_of_plugs(hass, plugs)
    return {POWER_SENSORS: found} if found else {}


def is_outlet(registered: entity_registry.RegistryEntry) -> bool:
    """Not a plug's settings, such as its child lock."""
    return registered.domain in OUTLET_DOMAINS and registered.entity_category is None


def is_power_sensor(registered: entity_registry.RegistryEntry) -> bool:
    """A sensor reporting watts. RolePlug's own Power sensors don't count."""
    return is_plugs_sensor_of(registered, SensorDeviceClass.POWER)


def is_energy_sensor(registered: entity_registry.RegistryEntry) -> bool:
    return is_plugs_sensor_of(registered, SensorDeviceClass.ENERGY)


def is_plugs_sensor_of(registered: entity_registry.RegistryEntry, what: SensorDeviceClass) -> bool:
    device_class = registered.device_class or registered.original_device_class
    return (
        registered.domain == SENSOR_DOMAIN
        and device_class == what
        and registered.platform != DOMAIN
    )
