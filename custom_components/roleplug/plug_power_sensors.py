"""Find the power sensors that belong to the plugs.

WHAT THIS DOES
    A smart plug that measures power usually shows up in Home Assistant as one
    device holding the switch and a power sensor. Given the plugs, this finds
    those sensors, so the forms and the RolePlug page can offer the right ones
    instead of every power sensor in the house. For a power strip that's one device,
    only the sensors of the outlet itself (outlet_power.py). Its outlets can also be child
    devices, parts of the strip: their sensors are on the part or on the strip.
    The other way round too: the power sensors that belong with a plug's own energy sensor.
READS
    The entity registry (which device each plug is on, and what else is on it), and the device
    registry (which devices are parts of one strip).
WRITES
    Nothing.
"""

from collections.abc import Callable

from homeassistant.components.sensor import SensorDeviceClass
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry, entity_registry
from homeassistant.helpers.device_registry import ChildDeviceEntry
from homeassistant.helpers.entity_registry import RegistryEntry

from .outlet_power import sensors_of_outlet_in_parts
from .settings_keys import DOMAIN, POWER_SENSORS

SENSOR_DOMAIN = "sensor"
OUTLET_DOMAINS = ("switch", "light", "fan")
"""What an outlet can show up as."""

type StripEntities = list[tuple[RegistryEntry, str | None]]
"""(entity, the child device it's on), or None if it's on the strip itself. A single plug is a strip with no parts."""


def power_sensors_of_plugs(hass: HomeAssistant, plugs: list[str]) -> list[str]:
    """The plugs' own power sensors, in plug order, each once. Empty if none report power."""
    found = [sensor for plug in plugs for sensor in power_sensors_of_plug(hass, plug)]
    return list(dict.fromkeys(found))


def power_sensors_of_plug(hass: HomeAssistant, plug: str) -> list[str]:
    return sensors_of_plug(plug, entities_on_strip_of(hass, plug), is_power_sensor_in_use)


def power_sensors_beside_energy_sensor(hass: HomeAssistant, energy_sensor: str) -> list[str]:
    """Those of the same outlet. Empty if it isn't a plug's, or nothing says which outlet it belongs to."""
    strip = entities_on_strip_of(hass, energy_sensor)
    for outlet in [each.entity_id for each, _part in strip if is_outlet(each)]:
        if energy_sensor in sensors_of_plug(outlet, strip, is_energy_sensor):
            return power_sensors_of_plug(hass, outlet)
    return []


def device_measures_power(hass: HomeAssistant, plug: str) -> bool:
    """Even if it's a power strip and nothing says which sensor is this outlet's."""
    strip = entities_on_strip_of(hass, plug)
    part = next((part for each, part in strip if each.entity_id == plug), None)
    return any(is_power_sensor_in_use(each) and on_part in (part, None) for each, on_part in strip)


def sensors_of_plug(plug: str, strip: StripEntities, is_wanted: Callable[[RegistryEntry], bool]) -> list[str]:
    outlets = {each.entity_id: each.unique_id for each, _part in strip if is_outlet(each) or each.entity_id == plug}
    sensors = {each.entity_id: each.unique_id for each, _part in strip if is_wanted(each)}
    if plug not in outlets:
        return []
    return sensors_of_outlet_in_parts(plug, outlets, sensors, {each.entity_id: part for each, part in strip})


def entities_on_strip_of(hass: HomeAssistant, entity_id: str) -> StripEntities:
    """Everything on its device, and on the devices that are parts of the same one.
    Disabled ones too: a disabled outlet still tells the others apart."""
    entities = entity_registry.async_get(hass)
    devices = device_registry.async_get(hass)
    registered = entities.async_get(entity_id)
    if registered is None or registered.device_id is None:
        return []
    device = devices.async_get(registered.device_id)
    whole = device.parent_device_id if isinstance(device, ChildDeviceEntry) else registered.device_id
    parts = [part.id for part in device_registry.async_entries_for_parent_device(devices, whole)]
    return [
        (each, None if device_id == whole else device_id)
        for device_id in (whole, *parts)
        for each in entity_registry.async_entries_for_device(entities, device_id, include_disabled_entities=True)
    ]


def suggested_power_sensors(hass: HomeAssistant, plugs: list[str]) -> dict[str, list[str]]:
    """Pre-fill for the forms: every plug's own power sensor, or nothing if none has one."""
    found = power_sensors_of_plugs(hass, plugs)
    return {POWER_SENSORS: found} if found else {}


def is_outlet(registered: RegistryEntry) -> bool:
    """Not a plug's settings, such as its child lock."""
    return registered.domain in OUTLET_DOMAINS and registered.entity_category is None


def is_power_sensor(registered: RegistryEntry) -> bool:
    """A sensor reporting watts. RolePlug's own Power sensors don't count."""
    return is_plugs_sensor_of(registered, SensorDeviceClass.POWER)


def is_power_sensor_in_use(registered: RegistryEntry) -> bool:
    return is_power_sensor(registered) and not registered.disabled_by


def is_energy_sensor(registered: RegistryEntry) -> bool:
    return is_plugs_sensor_of(registered, SensorDeviceClass.ENERGY)


def is_plugs_sensor_of(registered: RegistryEntry, what: SensorDeviceClass) -> bool:
    device_class = registered.device_class or registered.original_device_class
    return (
        registered.domain == SENSOR_DOMAIN
        and device_class == what
        and registered.platform != DOMAIN
    )
