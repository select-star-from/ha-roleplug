"""Tests for plug_power_sensors.py: finding the power sensor that belongs to a plug.

Most smart plugs that measure power come with a power sensor on the same device.
RolePlug finds it, so nobody has to hunt through every power sensor in the house.
"""

from homeassistant.core import HomeAssistant

from custom_components.roleplug.plug_power_sensors import power_sensors_of_plugs

from .plug_devices import register_plug_with_sensors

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
