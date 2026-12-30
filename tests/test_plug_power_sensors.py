"""Tests for plug_power_sensors.py: finding the power sensor that belongs to a plug.

Most smart plugs that measure power come with a power sensor on the same device.
RolePlug finds it, so nobody has to hunt through every power sensor in the house.
"""

from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry

from custom_components.roleplug.plug_power_sensors import (
    power_sensors_beside_energy_sensor,
    power_sensors_of_plugs,
)

from .plug_devices import (
    ENERGY,
    POWER,
    StripWithChildDevices,
    register_plug_with_sensors,
)

PLUG_WITHOUT_A_DEVICE = "switch.plug_with_no_device"


async def test_finds_the_power_sensor_on_the_plugs_device(hass: HomeAssistant):
    plug, power_sensor, _energy_sensor = register_plug_with_sensors(hass, "plug_d")
    assert power_sensors_of_plugs(hass, [plug]) == [power_sensor]


async def test_lists_each_plugs_sensor_in_plug_order(hass: HomeAssistant):
    first_plug, first_sensor, _ = register_plug_with_sensors(hass, "plug_d")
    second_plug, second_sensor, _ = register_plug_with_sensors(hass, "plug_e")
    assert power_sensors_of_plugs(hass, [second_plug, first_plug]) == [second_sensor, first_sensor]


async def test_a_plug_without_a_device_has_no_power_sensor(hass: HomeAssistant):
    assert power_sensors_of_plugs(hass, [PLUG_WITHOUT_A_DEVICE]) == []


async def test_an_outlet_on_a_child_device_has_the_sensor_beside_it(hass: HomeAssistant):
    strip = StripWithChildDevices(hass)
    first, second = strip.add("switch", "strip_1", outlet="1"), strip.add("switch", "strip_2", outlet="2")
    first_power = strip.add("sensor", "strip_1_power", outlet="1", measures=POWER)
    second_power = strip.add("sensor", "strip_2_power", outlet="2", measures=POWER)
    strip.add("sensor", "strip_power", measures=POWER)
    assert power_sensors_of_plugs(hass, [first]) == [first_power]
    assert power_sensors_of_plugs(hass, [second]) == [second_power]


async def test_an_outlet_on_a_child_device_finds_its_sensor_on_the_strip(hass: HomeAssistant):
    strip = StripWithChildDevices(hass)
    first, second = strip.add("switch", "strip_1", outlet="1"), strip.add("switch", "strip_2", outlet="2")
    first_power = strip.add("sensor", "strip_1_power", measures=POWER)
    second_power = strip.add("sensor", "strip_2_power", measures=POWER)
    strip.add("sensor", "strip_power", measures=POWER)
    assert power_sensors_of_plugs(hass, [first]) == [first_power]
    assert power_sensors_of_plugs(hass, [second]) == [second_power]


async def test_a_disabled_sensor_on_a_child_device_is_not_offered(hass: HomeAssistant):
    strip = StripWithChildDevices(hass)
    plug = strip.add("switch", "strip_1", outlet="1")
    strip.add("sensor", "strip_1_power", outlet="1", measures=POWER, disabled_by=entity_registry.RegistryEntryDisabler.USER)
    assert power_sensors_of_plugs(hass, [plug]) == []


async def test_the_strips_main_switch_does_not_get_the_sensors_of_outlets_on_child_devices(hass: HomeAssistant):
    strip = StripWithChildDevices(hass)
    main_switch = strip.add("switch", "strip")
    strip.add("switch", "strip_1", outlet="1")
    strip.add("switch", "strip_2", outlet="2")
    strip.add("sensor", "strip_1_power", measures=POWER)
    strip.add("sensor", "strip_2_power", measures=POWER)
    total = strip.add("sensor", "strip_power", measures=POWER)
    assert power_sensors_of_plugs(hass, [main_switch]) == [total]


async def test_an_outlets_energy_sensor_on_the_strip_leads_to_its_power_sensor(hass: HomeAssistant):
    strip = StripWithChildDevices(hass)
    for outlet in ("1", "2"):
        strip.add("switch", f"strip_{outlet}", outlet=outlet)
        strip.add("sensor", f"strip_{outlet}_power", outlet=outlet, measures=POWER)
    second_energy = strip.add("sensor", "strip_2_energy", measures=ENERGY)
    assert power_sensors_beside_energy_sensor(hass, second_energy) == ["sensor.strip_2_power"]
