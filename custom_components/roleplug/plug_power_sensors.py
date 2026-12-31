"""Find the power sensors that belong to the plugs.

WHAT THIS DOES
    A smart plug that measures power usually shows up in Home Assistant as one
    device holding the switch and a power sensor. Given the plugs, this finds
    those sensors, so the forms and the RolePlug page can offer the right ones
    instead of every power sensor in the house. For a power strip that's one device,
    only the sensors of the outlet itself (outlet_power.py). Its outlets can also be child
    devices, parts of the strip: their sensors are on the part or on the strip.
    The other way round too: the power sensors that count the same electricity as an energy sensor.
    Powercalc can add its estimates to a plug's device. They never go with the plug's own measurements,
    and stand in for them only if there are none (powercalc_sensors.py says which can).
    And which of the sensors someone chose have the same power in them.
READS
    The entity registry (which device each plug is on, and what else is on it), the device
    registry (which devices are parts of one strip), and what Powercalc saved for its sensors.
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
from .powercalc_sensors import (
    POWERCALC,
    PowercalcSensor,
    added_up_twice,
    counted_by_energy_sensor,
    estimate_for_plug,
    totals_including,
)
from .settings_keys import DOMAIN, POWER_SENSORS

SENSOR_DOMAIN = "sensor"
OUTLET_DOMAINS = ("switch", "light", "fan")
"""What an outlet can show up as."""
NOT_THE_PLUGS = (DOMAIN, POWERCALC)
"""Integrations that add sensors to a plug's device without the plug measuring anything."""

type StripEntities = list[tuple[RegistryEntry, str | None]]
"""(entity, the child device it's on), or None if it's on the strip itself. A single plug is a strip with no parts."""


def power_sensors_of_plugs(hass: HomeAssistant, plugs: list[str]) -> list[str]:
    """The plugs' own power sensors, in plug order, each once. Empty if none report power."""
    found = [sensor for plug in plugs for sensor in power_sensors_of_plug(hass, plug)]
    return list(dict.fromkeys(found))


def power_sensors_of_plug(hass: HomeAssistant, plug: str) -> list[str]:
    """What it measures itself. If it doesn't measure at all, Powercalc's estimate for its appliance."""
    strip = entities_on_strip_of(hass, plug)
    if measures_power(plug, strip):
        return sensors_of_plug(plug, strip, is_power_sensor_in_use)
    return estimate_for_plug(plug, powercalc_power_sensors(hass, strip))


def power_sensors_beside_energy_sensor(hass: HomeAssistant, energy_sensor: str) -> list[str]:
    """Those that count the same electricity: the same outlet's, and Powercalc's that have it in them.
    Empty if it isn't a plug's, or nothing says which outlet it belongs to."""
    strip = entities_on_strip_of(hass, energy_sensor)
    from_powercalc = powercalc_power_sensors(hass, strip)
    itself = next((each for each, _part in strip if each.entity_id == energy_sensor), None)
    if itself and itself.platform == POWERCALC:
        return counted_by_energy_sensor(as_powercalc_sensor(hass, itself), from_powercalc)
    for outlet in [each.entity_id for each, _part in strip if is_outlet(each)]:
        if energy_sensor in sensors_of_plug(outlet, strip, is_energy_sensor):
            found = power_sensors_of_plug(hass, outlet)
            return [*found, *totals_including(found, from_powercalc)]
    return []


def chosen_sensors_added_up_twice(hass: HomeAssistant, chosen: list[str]) -> list[str]:
    """Those with the same power in them. Only looks at Powercalc's, beside each other and the plugs' own."""
    entities = entity_registry.async_get(hass)
    registered = [each for sensor in chosen if (each := entities.async_get(sensor))]
    from_powercalc = [as_powercalc_sensor(hass, each) for each in registered if each.platform == POWERCALC and not each.disabled_by]
    measured_at = {
        plug: sensors_of_plug(plug, entities_on_strip_of(hass, plug), is_power_sensor_in_use)
        for plug in {each.plug for each in from_powercalc if each.plug}
    }
    return added_up_twice(chosen, from_powercalc, measured_at)


def device_measures_power(hass: HomeAssistant, plug: str) -> bool:
    """Even if it's a power strip and nothing says which sensor is this outlet's. An estimate isn't a measurement."""
    return measures_power(plug, entities_on_strip_of(hass, plug))


def measures_power(plug: str, strip: StripEntities) -> bool:
    part = next((part for each, part in strip if each.entity_id == plug), None)
    return any(is_power_sensor_in_use(each) and on_part in (part, None) for each, on_part in strip)


def powercalc_power_sensors(hass: HomeAssistant, strip: StripEntities) -> list[PowercalcSensor]:
    return [
        as_powercalc_sensor(hass, each)
        for each, _part in strip
        if each.platform == POWERCALC and measures(each, SensorDeviceClass.POWER) and not each.disabled_by
    ]


def as_powercalc_sensor(hass: HomeAssistant, registered: RegistryEntry) -> PowercalcSensor:
    setup_id = registered.config_entry_id
    setup = hass.config_entries.async_get_entry(setup_id) if setup_id else None
    # Newer versions of Powercalc keep some of it in the options.
    saved = {**setup.data, **setup.options} if setup else {}
    # Home Assistant only warns about an id that isn't text.
    return PowercalcSensor(registered.entity_id, str(registered.unique_id), setup_id, saved)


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


def is_power_sensor_in_use(registered: RegistryEntry) -> bool:
    return is_plugs_sensor_of(registered, SensorDeviceClass.POWER) and not registered.disabled_by


def is_energy_sensor(registered: RegistryEntry) -> bool:
    return is_plugs_sensor_of(registered, SensorDeviceClass.ENERGY)


def is_plugs_sensor_of(registered: RegistryEntry, what: SensorDeviceClass) -> bool:
    """Something the plug measures itself. RolePlug's own sensors and Powercalc's don't count."""
    return measures(registered, what) and registered.platform not in NOT_THE_PLUGS


def measures(registered: RegistryEntry, what: SensorDeviceClass) -> bool:
    return registered.domain == SENSOR_DOMAIN and (registered.device_class or registered.original_device_class) == what
