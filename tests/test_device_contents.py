"""Behaviour tests for device_contents.py: which entities a virtual switch's device holds."""

from custom_components.roleplug.device_contents import (
    AUTOMATIC_SCHEDULE,
    ENERGY,
    IN_SERVICE,
    PARTLY_ON,
    PLUG_OFFLINE,
    POWER,
    RUNNING,
    THE_SWITCH,
    entities_this_switch_needs,
    unique_id_for,
)
from custom_components.roleplug.settings_keys import (
    PLUGS,
    SCHEDULE_SWITCH,
    SHOW_AS,
    SHOW_AS_LIGHT,
    SHOW_AS_SWITCH,
    TRACK_ENERGY,
    TRACK_RUNNING,
    VIRTUAL_SWITCHES,
)


def test_plain_switch_has_the_switch_and_in_service_only():
    assert entities_this_switch_needs({SHOW_AS: SHOW_AS_SWITCH}) == {
        THE_SWITCH: "switch",
        IN_SERVICE: "switch",
    }


def test_shown_as_light_makes_the_switch_a_light():
    assert entities_this_switch_needs({SHOW_AS: SHOW_AS_LIGHT})[THE_SWITCH] == "light"


def test_schedule_switch_adds_automatic_schedule():
    assert AUTOMATIC_SCHEDULE in entities_this_switch_needs({SCHEDULE_SWITCH: True})


def test_running_adds_running_and_power_only():
    needed = entities_this_switch_needs({TRACK_RUNNING: True})
    assert needed[RUNNING] == "binary_sensor"
    assert needed[POWER] == "sensor"
    assert ENERGY not in needed


def test_energy_adds_power_and_energy_only():
    needed = entities_this_switch_needs({TRACK_ENERGY: True})
    assert needed[ENERGY] == "sensor"
    assert needed[POWER] == "sensor"
    assert RUNNING not in needed


def test_neither_adds_no_power_entities():
    needed = entities_this_switch_needs({TRACK_RUNNING: False, TRACK_ENERGY: False})
    assert not {RUNNING, POWER, ENERGY} & needed.keys()


def test_partly_on_needs_more_than_one_plug():
    assert PARTLY_ON not in entities_this_switch_needs({PLUGS: ["switch.plug_a"]})
    assert PARTLY_ON in entities_this_switch_needs({PLUGS: ["switch.plug_a", "switch.plug_b"]})
    assert PARTLY_ON in entities_this_switch_needs({VIRTUAL_SWITCHES: ["id_of_tree"]})
    assert PARTLY_ON in entities_this_switch_needs({PLUGS: ["switch.backyard_group"]}, has_group=True)


def test_plug_offline_needs_something_that_can_be_offline():
    assert PLUG_OFFLINE not in entities_this_switch_needs({PLUGS: []})
    assert PLUG_OFFLINE in entities_this_switch_needs({PLUGS: ["switch.plug_a"]})
    assert PLUG_OFFLINE in entities_this_switch_needs({VIRTUAL_SWITCHES: ["id_of_tree"]})


def test_unique_id_joins_entry_and_entity_key():
    assert unique_id_for("abc123", RUNNING) == "abc123_running"
