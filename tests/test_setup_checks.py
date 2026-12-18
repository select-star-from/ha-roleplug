"""Behaviour tests for setup_checks.py: the guardrails the forms use."""

from custom_components.virtual_switches.setup_checks import (
    NAME_IS_EMPTY,
    NAME_IS_TAKEN,
    NO_PLUGS_CHOSEN,
    NO_POWER_SENSOR_CHOSEN,
    PLUG_IS_USED_ELSEWHERE,
    check_basics,
    check_plugs,
    check_power_monitoring,
    find_plug_used_elsewhere,
)

PORCH = "Porch Lights"
PLUG_A = "switch.plug_a"
PLUG_B = "switch.plug_b"
SENSOR = "sensor.plug_a_power"


def test_name_is_required():
    assert check_basics("   ", other_names=[]) == {"name": NAME_IS_EMPTY}


def test_name_already_used_by_another_switch_is_refused_ignoring_case():
    assert check_basics("porch lights", other_names=[PORCH]) == {"name": NAME_IS_TAKEN}


def test_good_name_passes():
    assert check_basics("Light-up Dog", other_names=[PORCH]) == {}


def test_at_least_one_plug_is_required():
    assert check_plugs([], plugs_used_elsewhere={}) == {"plugs": NO_PLUGS_CHOSEN}


def test_plug_used_by_another_switch_is_refused():
    assert check_plugs([PLUG_A], plugs_used_elsewhere={PLUG_A: PORCH}) == {"plugs": PLUG_IS_USED_ELSEWHERE}


def test_form_can_name_the_plug_and_the_switch_using_it():
    assert find_plug_used_elsewhere([PLUG_B, PLUG_A], {PLUG_A: PORCH}) == (PLUG_A, PORCH)
    assert find_plug_used_elsewhere([PLUG_B], {PLUG_A: PORCH}) is None


def test_power_monitoring_needs_a_sensor():
    assert check_power_monitoring(True, None) == {"power_sensor": NO_POWER_SENSOR_CHOSEN}


def test_power_monitoring_off_needs_nothing():
    assert check_power_monitoring(False, None) == {}
    assert check_power_monitoring(True, SENSOR) == {}
