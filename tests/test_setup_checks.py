"""Behaviour tests for setup_checks.py: the guardrails the forms use."""

from custom_components.roleplug.plug_sharing import OtherSwitch
from custom_components.roleplug.setup_checks import (
    ICON_NOT_VALID,
    NAME_IS_EMPTY,
    NAME_IS_TAKEN,
    NO_POWER_SENSOR_CHOSEN,
    PLUG_IS_IN_SERVICE_ELSEWHERE,
    SEASON_DATE_NOT_A_DAY,
    SEASON_NEEDS_A_DATE,
    check_basics,
    check_icon,
    check_power,
    check_season,
    check_season_answer,
    check_shared_plugs,
)

PORCH = "Porch Lights"
PLUG_A = "switch.plug_a"
PLUG_B = "switch.plug_b"
SENSOR = "sensor.plug_a_power"
NO_SENSORS: list[str] = []


def test_name_is_required():
    assert check_basics("   ", other_names=[]) == {"name": NAME_IS_EMPTY}


def test_name_already_used_by_another_switch_is_refused_ignoring_case():
    assert check_basics("porch lights", other_names=[PORCH]) == {"name": NAME_IS_TAKEN}


def test_a_name_that_shows_as_nothing_is_no_name():
    zero_width_space = "\u200b"
    assert check_basics(zero_width_space, other_names=[]) == {"name": NAME_IS_EMPTY}


def test_two_names_that_look_the_same_are_the_same():
    accent_as_a_character_of_its_own = "Cafe\u0301"
    assert check_basics(accent_as_a_character_of_its_own, other_names=["Café"]) == {"name": NAME_IS_TAKEN}


def test_an_icon_needs_its_set_and_its_name():
    for fine in (None, "", "mdi:pump"):
        assert check_icon(fine) == {}
    for wrong in ("pump", "mdi:", ":pump", "mdi: pump"):
        assert check_icon(wrong) == {"icon": ICON_NOT_VALID}


def test_good_name_passes():
    assert check_basics("Garden Lights", other_names=[PORCH]) == {}


IN_SERVICE = True
OUT_OF_SERVICE = False
PORCH_IN_SERVICE = OtherSwitch(switch_id="porch", name=PORCH, plugs=[PLUG_A], in_service=IN_SERVICE)
PORCH_OUT_OF_SERVICE = OtherSwitch(switch_id="porch", name=PORCH, plugs=[PLUG_A], in_service=OUT_OF_SERVICE)


def test_in_service_switch_cannot_take_a_plug_another_in_service_switch_uses():
    assert check_shared_plugs([PLUG_A], IN_SERVICE, [PORCH_IN_SERVICE]) == {"plugs": PLUG_IS_IN_SERVICE_ELSEWHERE}


def test_out_of_service_switch_can_share_a_plug_with_an_in_service_one():
    assert check_shared_plugs([PLUG_A], OUT_OF_SERVICE, [PORCH_IN_SERVICE]) == {}


def test_in_service_switch_can_share_a_plug_with_an_out_of_service_one():
    assert check_shared_plugs([PLUG_A, PLUG_B], IN_SERVICE, [PORCH_OUT_OF_SERVICE]) == {}


RUNNING_ON, RUNNING_OFF = True, False
ENERGY_ON, ENERGY_OFF = True, False


def test_running_or_energy_needs_a_sensor():
    assert check_power(RUNNING_ON, ENERGY_OFF, NO_SENSORS) == {"power_sensors": NO_POWER_SENSOR_CHOSEN}
    assert check_power(RUNNING_OFF, ENERGY_ON, NO_SENSORS) == {"power_sensors": NO_POWER_SENSOR_CHOSEN}


def test_neither_needs_nothing():
    assert check_power(RUNNING_OFF, ENERGY_OFF, NO_SENSORS) == {}
    assert check_power(RUNNING_ON, ENERGY_ON, [SENSOR]) == {}


CHRISTMAS_STARTS = "12-01"
CHRISTMAS_ENDS = "01-06"
NOT_A_DAY = "02-30"
LEAP_DAY = "02-29"


def test_in_service_by_date_takes_one_date_both_or_neither():
    assert check_season(None, None) == {}
    assert check_season(CHRISTMAS_STARTS, CHRISTMAS_ENDS) == {}
    assert check_season(CHRISTMAS_STARTS, None) == {}
    assert check_season(None, CHRISTMAS_ENDS) == {}
    assert check_season(LEAP_DAY, None) == {}


def test_in_service_by_date_refuses_a_day_that_doesnt_exist():
    assert check_season(NOT_A_DAY, CHRISTMAS_ENDS) == {"in_service_from": SEASON_DATE_NOT_A_DAY}


def test_turning_in_service_by_date_on_needs_at_least_one_date():
    assert check_season_answer(True, None, None) == {"in_service_from": SEASON_NEEDS_A_DATE}
    assert check_season_answer(True, None, CHRISTMAS_ENDS) == {}
    assert check_season_answer(False, None, None) == {}
