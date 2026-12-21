"""Tests for settings_upgrades.py: saved settings from older versions, brought up to date."""

from custom_components.roleplug.settings_upgrades import split_power_monitoring
from custom_components.roleplug.settings_keys import (
    NAME,
    OLD_POWER_MONITORING,
    TRACK_ENERGY,
    TRACK_RUNNING,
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
