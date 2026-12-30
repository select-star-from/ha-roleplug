"""Tests for outlet_power.py: which power sensor belongs to which outlet of a power strip."""

import pytest

from custom_components.roleplug.outlet_power import (
    sensors_of_outlet,
    sensors_of_outlet_in_parts,
)

FIRST, SECOND, WHOLE = "switch.strip_1", "switch.strip_2", "switch.strip"
FIRST_POWER, SECOND_POWER, WHOLE_POWER = "sensor.strip_1_power", "sensor.strip_2_power", "sensor.strip_power"
OUTLETS = {FIRST: "aa-1", SECOND: "aa-2"}
SENSORS = {FIRST_POWER: "aa-1-power", SECOND_POWER: "aa-2-power"}
TOTAL = {WHOLE_POWER: "aa-power"}


def test_each_outlet_has_its_own_sensor():
    assert sensors_of_outlet(FIRST, OUTLETS, SENSORS) == [FIRST_POWER]
    assert sensors_of_outlet(SECOND, OUTLETS, SENSORS) == [SECOND_POWER]


def test_the_strips_total_is_not_added_to_an_outlet():
    assert sensors_of_outlet(FIRST, OUTLETS, {**TOTAL, **SENSORS}) == [FIRST_POWER]


def test_the_strips_main_switch_has_the_total():
    assert sensors_of_outlet(WHOLE, {WHOLE: "aa", **OUTLETS}, {**TOTAL, **SENSORS}) == [WHOLE_POWER]


@pytest.mark.parametrize(
    ("outlet_ids", "sensor_ids"),
    [
        (("0x01_switch_l1_mqtt", "0x01_switch_l2_mqtt"), ("0x01_power_l1_mqtt", "0x01_power_l2_mqtt")),
        (("AABB-switch:0", "AABB-switch:1"), ("AABB-switch:0-power", "AABB-switch:1-power")),
        (("00:0d:6f-1", "00:0d:6f-2"), ("00:0d:6f-1-2820", "00:0d:6f-2-2820")),
    ],
)
def test_the_integrations_own_ids_tell_them_apart_after_renaming(outlet_ids, sensor_ids):
    outlets = dict(zip(("switch.tv", "switch.lamp"), outlet_ids, strict=True))
    sensors = dict(zip(("sensor.b", "sensor.a"), sensor_ids, strict=True))
    assert sensors_of_outlet("switch.tv", outlets, sensors) == ["sensor.b"]
    assert sensors_of_outlet("switch.lamp", outlets, sensors) == ["sensor.a"]


def test_entity_ids_tell_them_apart_if_the_integrations_ids_do_not():
    outlets = {FIRST: "x", SECOND: "y"}
    assert sensors_of_outlet(FIRST, outlets, {FIRST_POWER: "p", SECOND_POWER: "q"}) == [FIRST_POWER]


def test_an_outlet_without_a_sensor_does_not_get_anothers():
    assert sensors_of_outlet(FIRST, OUTLETS, {SECOND_POWER: "aa-2-power"}) == []
    assert sensors_of_outlet(FIRST, OUTLETS, {SECOND_POWER: "aa-2-power", **TOTAL}) == []


def test_a_strip_with_one_sensor_for_everything_uses_that():
    assert sensors_of_outlet(FIRST, OUTLETS, TOTAL) == [WHOLE_POWER]


def test_when_nothing_tells_them_apart_none_is_guessed():
    assert sensors_of_outlet("switch.tv", {"switch.tv": "x", "switch.lamp": "y"}, {"sensor.b": "p", "sensor.a": "q"}) == []


def test_a_plug_with_one_outlet_keeps_all_its_sensors():
    assert sensors_of_outlet(FIRST, {FIRST: "aa-1"}, SENSORS) == list(SENSORS)


PART_ONE, PART_TWO, ON_THE_STRIP = "part one", "part two", None
OUTLETS_IN_PARTS = {FIRST: PART_ONE, SECOND: PART_TWO}


def test_in_parts_the_sensor_on_the_outlets_own_part_wins_whatever_its_id():
    part_of = {**OUTLETS_IN_PARTS, "sensor.b": PART_ONE, "sensor.a": PART_TWO, WHOLE_POWER: ON_THE_STRIP}
    sensors = {"sensor.b": "p", "sensor.a": "q", **TOTAL}
    assert sensors_of_outlet_in_parts(FIRST, OUTLETS, sensors, part_of) == ["sensor.b"]


def test_in_parts_another_parts_sensor_is_never_this_outlets():
    part_of = {**OUTLETS_IN_PARTS, "sensor.a": PART_TWO}
    assert sensors_of_outlet_in_parts(FIRST, OUTLETS, {"sensor.a": "q"}, part_of) == []


def test_in_parts_an_outlet_without_a_sensor_does_not_get_the_strips_total_if_another_has_its_own():
    part_of = {**OUTLETS_IN_PARTS, SECOND_POWER: PART_TWO, WHOLE_POWER: ON_THE_STRIP}
    sensors = {SECOND_POWER: "aa-2-power", **TOTAL}
    assert sensors_of_outlet_in_parts(FIRST, OUTLETS, sensors, part_of) == []


def test_in_parts_one_sensor_on_the_strip_for_everything_is_used():
    part_of = {**OUTLETS_IN_PARTS, WHOLE_POWER: ON_THE_STRIP}
    assert sensors_of_outlet_in_parts(FIRST, OUTLETS, TOTAL, part_of) == [WHOLE_POWER]


def test_in_parts_two_outlets_on_one_part_are_still_told_apart():
    part_of = dict.fromkeys((*OUTLETS, *SENSORS), PART_ONE)
    assert sensors_of_outlet_in_parts(SECOND, OUTLETS, SENSORS, part_of) == [SECOND_POWER]
