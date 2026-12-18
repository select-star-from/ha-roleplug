"""Behaviour tests for device_contents.py: which entities a virtual switch's device holds."""

from custom_components.virtual_switches.device_contents import (
    AUTOMATIC_SCHEDULE,
    ENERGY,
    IN_USE_THIS_SEASON,
    POWER,
    RUNNING,
    THE_SWITCH,
    entities_this_switch_needs,
    unique_id_for,
)
from custom_components.virtual_switches.settings_keys import (
    POWER_MONITORING,
    SCHEDULE_SWITCH,
    SHOW_AS,
    SHOW_AS_LIGHT,
    SHOW_AS_SWITCH,
)


def test_plain_switch_has_the_switch_and_in_use_this_season_only():
    assert entities_this_switch_needs({SHOW_AS: SHOW_AS_SWITCH}) == {
        THE_SWITCH: "switch",
        IN_USE_THIS_SEASON: "switch",
    }


def test_shown_as_light_makes_the_switch_a_light():
    assert entities_this_switch_needs({SHOW_AS: SHOW_AS_LIGHT})[THE_SWITCH] == "light"


def test_schedule_switch_adds_automatic_schedule():
    assert AUTOMATIC_SCHEDULE in entities_this_switch_needs({SCHEDULE_SWITCH: True})


def test_power_monitoring_adds_running_power_and_energy():
    needed = entities_this_switch_needs({POWER_MONITORING: True})
    assert needed[RUNNING] == "binary_sensor"
    assert needed[POWER] == "sensor"
    assert needed[ENERGY] == "sensor"


def test_unique_id_joins_entry_and_entity_key():
    assert unique_id_for("abc123", RUNNING) == "abc123_running"
