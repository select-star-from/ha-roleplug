"""Tests for powercalc_sensors.py: which of Powercalc's sensors is the appliance's, and what each counts."""

import pytest

from custom_components.roleplug.powercalc_sensors import (
    PowercalcSensor,
    added_up_twice,
    counted_by_energy_sensor,
    estimate_for_plug,
    totals_including,
)

PLUG, OTHER_PLUG = "switch.plug", "switch.other_plug"
MEASURED = "sensor.plug_power"
FROM_THE_LIBRARY = {"entity_id": PLUG, "manufacturer": "avm", "model": "FRITZ!DECT 210"}
FIFTY_WATTS = {"entity_id": PLUG, "fixed": {"power": 50}}
WITH_TOTALS = {**FROM_THE_LIBRARY, "appliance_power_sensor": MEASURED}

DEVICE_POWER = PowercalcSensor("sensor.device_power", "pc_1", "setup", WITH_TOTALS)
DEVICE_ENERGY = PowercalcSensor("sensor.device_energy", "pc_1_energy", "setup", WITH_TOTALS)
TOTAL_POWER = PowercalcSensor("sensor.total_power", "setup_total", "setup", WITH_TOTALS)
TOTAL_ENERGY = PowercalcSensor("sensor.total_energy", "setup_total_energy", "setup", WITH_TOTALS)
OF_ANOTHER_PLUG = PowercalcSensor("sensor.other", "pc_2", "other_setup", {"entity_id": OTHER_PLUG, "fixed": {"power": 5}})
ALL = [DEVICE_POWER, TOTAL_POWER, OF_ANOTHER_PLUG]


@pytest.mark.parametrize(("saved", "is_the_appliances"), [
    (FIFTY_WATTS, True),
    ({"entity_id": PLUG, "linear": {"min_power": 1, "max_power": 60}}, True),
    ({"entity_id": PLUG, "playbook": {"playbooks": {"cotton": "cotton.csv"}}}, True),
    ({**FROM_THE_LIBRARY, "fixed": {"power": 50}}, True),  # a plug from the library that doesn't measure
    (FROM_THE_LIBRARY, False),
    ({**FROM_THE_LIBRARY, "fixed": {}}, False),
    ({"entity_id": PLUG, "multi_switch": {"power": 0.8}}, False),  # what the strip itself uses
    ({**FIFTY_WATTS, "entity_id": OTHER_PLUG}, False),
    ({}, False),  # set up in YAML
])
def test_only_what_someone_entered_for_this_plug_is_its_appliances(saved, is_the_appliances):
    sensor = PowercalcSensor("sensor.estimate", "pc_1", "setup", saved)
    assert estimate_for_plug(PLUG, [sensor, OF_ANOTHER_PLUG]) == (["sensor.estimate"] if is_the_appliances else [])


def test_two_estimates_for_one_plug_are_never_added_up():
    twice = [PowercalcSensor(f"sensor.{each}", each, each, FIFTY_WATTS) for each in ("one", "two")]
    assert estimate_for_plug(PLUG, twice) == []


def test_a_total_is_never_the_estimate():
    total = PowercalcSensor("sensor.total_power", "setup_total", "setup", {**WITH_TOTALS, "fixed": {"power": 50}})
    assert estimate_for_plug(PLUG, [total]) == []


def test_a_total_includes_the_measurement_it_was_made_from():
    assert totals_including([MEASURED], ALL) == ["sensor.total_power"]
    assert totals_including(["sensor.something_else"], ALL) == []


@pytest.mark.parametrize(("energy", "expected"), [
    # Not the plug's own measurement: Device energy is only what the plug itself uses.
    (DEVICE_ENERGY, {"sensor.device_power", "sensor.total_power"}),
    (TOTAL_ENERGY, {"sensor.device_power", "sensor.total_power", MEASURED}),
    (PowercalcSensor("sensor.today", "setup_total_energy_daily", "setup", WITH_TOTALS), {"sensor.device_power", "sensor.total_power", MEASURED}),
    (PowercalcSensor("sensor.unknown", "something", "third_setup"), set()),
])
def test_what_an_energy_sensor_counts(energy, expected):
    assert set(counted_by_energy_sensor(energy, ALL)) == expected


def test_sensors_set_up_in_yaml_belong_together_by_their_ids():
    first, second = PowercalcSensor("sensor.first", "lamp"), PowercalcSensor("sensor.second", "fan")
    assert counted_by_energy_sensor(PowercalcSensor("sensor.energy", "lamp_energy"), [first, second]) == ["sensor.first"]


ESTIMATE = PowercalcSensor("sensor.estimate", "pc_3", "third_setup", FIFTY_WATTS)
FOR_NO_ENTITY, ALSO_FOR_NO_ENTITY = [
    PowercalcSensor(f"sensor.{each}", each, each, {"entity_id": "sensor.dummy", "fixed": {"power": 5}}) for each in ("router", "doorbell")
]
SECOND_ESTIMATE = PowercalcSensor("sensor.second_estimate", "pc_4", "fourth_setup", FIFTY_WATTS)


@pytest.mark.parametrize(("chosen", "twice"), [
    ([MEASURED], []),
    ([MEASURED, DEVICE_POWER], []),  # the plug's own watt is really used too
    ([MEASURED, TOTAL_POWER], [MEASURED, TOTAL_POWER]),
    ([DEVICE_POWER, TOTAL_POWER], [DEVICE_POWER, TOTAL_POWER]),
    ([MEASURED, DEVICE_POWER, TOTAL_POWER], [MEASURED, DEVICE_POWER, TOTAL_POWER]),
    ([MEASURED, ESTIMATE], [MEASURED, ESTIMATE]),
    ([ESTIMATE, SECOND_ESTIMATE], [ESTIMATE, SECOND_ESTIMATE]),
    ([MEASURED, OF_ANOTHER_PLUG], []),
    ([ESTIMATE, OF_ANOTHER_PLUG], []),
    ([FOR_NO_ENTITY, ALSO_FOR_NO_ENTITY], []),
    ([OF_ANOTHER_PLUG, TOTAL_POWER, "sensor.fridge", MEASURED], [TOTAL_POWER, MEASURED]),
])
def test_which_chosen_sensors_have_the_same_power_in_them(chosen, twice):
    def ids(sensors):
        return [each if isinstance(each, str) else each.entity_id for each in sensors]

    from_powercalc = [each for each in chosen if isinstance(each, PowercalcSensor)]
    assert added_up_twice(ids(chosen), from_powercalc, {PLUG: [MEASURED]}) == ids(twice)
