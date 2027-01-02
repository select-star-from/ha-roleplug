"""Tests for plug_power_sensors.py: finding the power sensor that belongs to a plug.

Most smart plugs that measure power come with a power sensor on the same device.
RolePlug finds it, so nobody has to hunt through every power sensor in the house.
"""

import pytest
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry

from custom_components.roleplug.plug_power_sensors import (
    chosen_sensors_added_up_twice,
    device_measures_power,
    power_sensors_beside_energy_sensor,
    power_sensors_of_plugs,
)

from .plug_devices import (
    ENERGY,
    POWER,
    PowercalcOn,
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


# ── Beside Powercalc, which adds sensors of its own to a plug's device ────
FIFTY_WATTS = {"power": 50}


def register_plug_that_does_not_measure(hass: HomeAssistant, name: str = "plug_d") -> str:
    plug, power, energy = register_plug_with_sensors(hass, name)
    for sensor in (power, energy):
        entity_registry.async_get(hass).async_remove(sensor)
    return plug


async def test_powercalcs_sensors_are_not_added_to_the_plugs_own(hass: HomeAssistant):
    plug, own, _energy = register_plug_with_sensors(hass, "plug_d")
    powercalc = PowercalcOn(hass, plug, appliance_power_sensor=own)
    powercalc.add_estimate("device_power")
    assert power_sensors_of_plugs(hass, [plug]) == [own]
    powercalc.add_totals("total_power")
    assert power_sensors_of_plugs(hass, [plug]) == [own]
    assert device_measures_power(hass, plug)


async def test_an_estimate_someone_entered_stands_in_for_a_plug_that_does_not_measure(hass: HomeAssistant):
    plug = register_plug_that_does_not_measure(hass)
    estimate, _energy = PowercalcOn(hass, plug, fixed=FIFTY_WATTS).add_estimate("heater_power")
    assert power_sensors_of_plugs(hass, [plug]) == [estimate]
    assert not device_measures_power(hass, plug)


async def test_an_estimate_does_not_stand_in_for_a_plug_that_measures(hass: HomeAssistant):
    plug, own, _energy = register_plug_with_sensors(hass, "plug_d")
    PowercalcOn(hass, plug, fixed=FIFTY_WATTS).add_estimate("heater_power")
    assert power_sensors_of_plugs(hass, [plug]) == [own]


async def test_device_power_alone_is_never_the_appliances(hass: HomeAssistant):
    plug = register_plug_that_does_not_measure(hass)
    PowercalcOn(hass, plug).add_estimate("whatever_someone_called_it")
    assert power_sensors_of_plugs(hass, [plug]) == []
    assert not device_measures_power(hass, plug)


async def test_an_estimate_set_up_in_yaml_or_disabled_is_not_offered(hass: HomeAssistant):
    plug = register_plug_that_does_not_measure(hass)
    powercalc = PowercalcOn(hass, plug, fixed=FIFTY_WATTS)
    powercalc.add("from_yaml", "yaml_id", config_entry=None)
    powercalc.add("disabled", "other_id", disabled_by=entity_registry.RegistryEntryDisabler.USER)
    assert power_sensors_of_plugs(hass, [plug]) == []


async def test_what_powercalc_keeps_in_its_options_counts_too(hass: HomeAssistant):
    plug = register_plug_that_does_not_measure(hass)
    powercalc = PowercalcOn(hass, plug)
    estimate, _energy = powercalc.add_estimate("heater_power")
    hass.config_entries.async_update_entry(powercalc.entry, options={"fixed": FIFTY_WATTS})
    assert power_sensors_of_plugs(hass, [plug]) == [estimate]


@pytest.mark.parametrize("in_parts", [False, True], ids=["one device", "child devices"])
async def test_a_strip_that_measures_keeps_its_own_sensors(hass: HomeAssistant, in_parts):
    strip = StripWithChildDevices(hass)
    plugs, own = [], []
    for number in ("1", "2"):
        outlet = number if in_parts else None
        plugs.append(strip.add("switch", f"strip_{number}", outlet=outlet))
        own.append(strip.add("sensor", f"strip_{number}_power", outlet=outlet, measures=POWER))
        PowercalcOn(hass, plugs[-1]).add_estimate(f"strip_{number}_device_power")
    assert [power_sensors_of_plugs(hass, [plug]) for plug in plugs] == [[each] for each in own]


@pytest.mark.parametrize("in_parts", [False, True], ids=["one device", "child devices"])
async def test_each_outlet_of_a_strip_that_does_not_measure_gets_its_own_estimate(hass: HomeAssistant, in_parts):
    strip = StripWithChildDevices(hass)
    first, second, third = [strip.add("switch", f"strip_{each}", outlet=each if in_parts else None) for each in "123"]
    PowercalcOn(hass, first, multi_switch={"power": 0.8}).add("strip_device_power", "strip_itself")
    heater, _energy = PowercalcOn(hass, first, fixed=FIFTY_WATTS).add_estimate("heater_power")
    fan, _energy = PowercalcOn(hass, second, fixed=FIFTY_WATTS).add_estimate("fan_power")
    assert power_sensors_of_plugs(hass, [first]) == [heater]
    assert power_sensors_of_plugs(hass, [second]) == [fan]
    assert power_sensors_of_plugs(hass, [third]) == []


async def test_a_strip_that_measures_something_unclear_gets_no_estimate_instead(hass: HomeAssistant):
    strip = StripWithChildDevices(hass)
    plug = strip.add("switch", "strip_1")
    strip.add("switch", "strip_2")
    for unclear in ("left", "right"):
        strip.add("sensor", unclear, measures=POWER)
    PowercalcOn(hass, plug, fixed=FIFTY_WATTS).add_estimate("heater_power")
    assert power_sensors_of_plugs(hass, [plug]) == []


async def test_what_each_energy_sensor_beside_powercalc_counts(hass: HomeAssistant):
    plug, own, own_energy = register_plug_with_sensors(hass, "plug_d")
    powercalc = PowercalcOn(hass, plug, appliance_power_sensor=own)
    device, device_energy = powercalc.add_estimate("device_power")
    total, total_energy = powercalc.add_totals("total_power")
    assert set(power_sensors_beside_energy_sensor(hass, own_energy)) == {own, total}
    assert set(power_sensors_beside_energy_sensor(hass, device_energy)) == {device, total}
    assert set(power_sensors_beside_energy_sensor(hass, total_energy)) == {own, device, total}


async def test_the_plugs_own_sensor_and_an_estimate_for_it_are_the_same_power(hass: HomeAssistant):
    plug, own, _energy = register_plug_with_sensors(hass, "plug_d")
    _other_plug, other, _energy = register_plug_with_sensors(hass, "plug_e")
    estimate, _energy = PowercalcOn(hass, plug, fixed=FIFTY_WATTS).add_estimate("heater_power")
    device_power, _energy = PowercalcOn(hass, _other_plug).add_estimate("device_power")
    assert chosen_sensors_added_up_twice(hass, [own, other, device_power, estimate, "sensor.gone"]) == [own, estimate]
    assert chosen_sensors_added_up_twice(hass, [own, other, device_power]) == []


@pytest.mark.parametrize("odd", [["switch.plug_d"], {"id": "switch.plug_d"}, 5, True, None, ""], ids=str)
@pytest.mark.parametrize("saved_as", ["entity_id", "appliance_power_sensor", "fixed"])
async def test_something_unexpected_from_powercalc_never_gets_in_the_way_of_the_plugs_own(hass: HomeAssistant, saved_as, odd):
    plug, own, own_energy = register_plug_with_sensors(hass, "plug_d")
    powercalc = PowercalcOn(hass, plug, **{"fixed": FIFTY_WATTS, "appliance_power_sensor": own})
    hass.config_entries.async_update_entry(powercalc.entry, data={**powercalc.entry.data, saved_as: odd})
    estimate, estimated_energy = powercalc.add_estimate("heater_power")
    total, total_energy = powercalc.add_totals("total_power")
    assert power_sensors_of_plugs(hass, [plug]) == [own]
    assert own in power_sensors_beside_energy_sensor(hass, own_energy)
    # What these find doesn't matter here, only that they answer.
    for energy in (estimated_energy, total_energy):
        power_sensors_beside_energy_sensor(hass, energy)
    chosen_sensors_added_up_twice(hass, [own, estimate, total])


@pytest.mark.expect_in_log("has a non string unique_id")
async def test_an_odd_id_from_powercalc_does_not_get_in_the_way_either(hass: HomeAssistant):
    plug, own, own_energy = register_plug_with_sensors(hass, "plug_d")
    odd = PowercalcOn(hass, plug, fixed=FIFTY_WATTS).add("heater_power", 12345)
    assert power_sensors_of_plugs(hass, [plug]) == [own]
    assert power_sensors_beside_energy_sensor(hass, own_energy) == [own]
    assert chosen_sensors_added_up_twice(hass, [own, odd]) == [own, odd]


async def test_a_disabled_outlet_still_tells_the_others_apart(hass: HomeAssistant):
    """Or the only one left would get the sensors of both."""
    strip = StripWithChildDevices(hass)
    first = strip.add("switch", "strip_1")
    strip.add("switch", "strip_2", disabled_by=entity_registry.RegistryEntryDisabler.USER)
    first_power = strip.add("sensor", "strip_1_power", measures=POWER)
    strip.add("sensor", "strip_2_power", measures=POWER)
    assert power_sensors_of_plugs(hass, [first]) == [first_power]
