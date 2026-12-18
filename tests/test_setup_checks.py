"""Behaviour tests for setup_checks.py: the guardrails the forms use."""

from custom_components.virtual_switches.setup_checks import (
    NAME_IS_EMPTY,
    NAME_IS_TAKEN,
    NO_PLUGS_CHOSEN,
    NO_POWER_SENSOR_CHOSEN,
    PLUG_IS_IN_SERVICE_ELSEWHERE,
    check_basics,
    check_plugs,
    check_power_monitoring,
    check_shared_plugs,
)
from custom_components.virtual_switches.plug_sharing import OtherSwitch

PORCH = "Porch Lights"
PLUG_A = "switch.plug_a"
PLUG_B = "switch.plug_b"
SENSOR = "sensor.plug_a_power"


def test_name_is_required():
    assert check_basics("   ", other_names=[]) == {"name": NAME_IS_EMPTY}


def test_name_already_used_by_another_switch_is_refused_ignoring_case():
    assert check_basics("porch lights", other_names=[PORCH]) == {"name": NAME_IS_TAKEN}


def test_good_name_passes():
    assert check_basics("Garden Lights", other_names=[PORCH]) == {}


IN_SERVICE = True
OUT_OF_SERVICE = False
PORCH_IN_SERVICE = OtherSwitch(entry_id="porch", name=PORCH, plugs=[PLUG_A], in_service=IN_SERVICE)
PORCH_OUT_OF_SERVICE = OtherSwitch(entry_id="porch", name=PORCH, plugs=[PLUG_A], in_service=OUT_OF_SERVICE)


def test_at_least_one_plug_is_required():
    assert check_plugs([]) == {"plugs": NO_PLUGS_CHOSEN}


def test_a_plug_may_be_shared_with_another_switch():
    assert check_plugs([PLUG_A]) == {}


def test_in_service_switch_cannot_take_a_plug_another_in_service_switch_uses():
    assert check_shared_plugs([PLUG_A], IN_SERVICE, [PORCH_IN_SERVICE]) == {"plugs": PLUG_IS_IN_SERVICE_ELSEWHERE}


def test_out_of_service_switch_can_share_a_plug_with_an_in_service_one():
    assert check_shared_plugs([PLUG_A], OUT_OF_SERVICE, [PORCH_IN_SERVICE]) == {}


def test_in_service_switch_can_share_a_plug_with_an_out_of_service_one():
    assert check_shared_plugs([PLUG_A, PLUG_B], IN_SERVICE, [PORCH_OUT_OF_SERVICE]) == {}


def test_power_monitoring_needs_a_sensor():
    assert check_power_monitoring(True, None) == {"power_sensor": NO_POWER_SENSOR_CHOSEN}


def test_power_monitoring_off_needs_nothing():
    assert check_power_monitoring(False, None) == {}
    assert check_power_monitoring(True, SENSOR) == {}
