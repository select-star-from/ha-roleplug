"""Tests for settings_upgrades.py: saved settings from older versions, brought up to date."""

from custom_components.roleplug.settings_keys import (
    NAME,
    OLD_POWER_MONITORING,
    OLD_POWER_SENSOR,
    POWER_SENSORS,
    TRACK_ENERGY,
    TRACK_RUNNING,
)
from custom_components.roleplug.settings_upgrades import (
    list_power_sensors,
    split_power_monitoring,
)

DEHUMIDIFIER = {NAME: "Dehumidifier"}


def test_power_monitoring_on_becomes_running_and_energy_on():
    upgraded = split_power_monitoring({**DEHUMIDIFIER, OLD_POWER_MONITORING: True})
    assert upgraded == {**DEHUMIDIFIER, TRACK_RUNNING: True, TRACK_ENERGY: True}


def test_power_monitoring_off_becomes_both_off():
    upgraded = split_power_monitoring({**DEHUMIDIFIER, OLD_POWER_MONITORING: False})
    assert upgraded == {**DEHUMIDIFIER, TRACK_RUNNING: False, TRACK_ENERGY: False}


def test_settings_already_split_are_left_alone():
    already_split = {**DEHUMIDIFIER, TRACK_RUNNING: True, TRACK_ENERGY: False}
    assert split_power_monitoring(already_split) == already_split


PLUG_POWER = "sensor.plug_power"
NO_SENSOR = None


def test_the_one_power_sensor_becomes_a_list_of_one():
    upgraded = list_power_sensors({**DEHUMIDIFIER, OLD_POWER_SENSOR: PLUG_POWER})
    assert upgraded == {**DEHUMIDIFIER, POWER_SENSORS: [PLUG_POWER]}


def test_no_power_sensor_becomes_no_list():
    assert list_power_sensors({**DEHUMIDIFIER, OLD_POWER_SENSOR: NO_SENSOR}) == DEHUMIDIFIER


def test_settings_already_listing_power_sensors_are_left_alone():
    already_listed = {**DEHUMIDIFIER, POWER_SENSORS: [PLUG_POWER]}
    assert list_power_sensors(already_listed) == already_listed
