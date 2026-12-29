"""Behaviour tests for switch_state.py: how plug states become the virtual switch's state."""

from custom_components.roleplug.settings_keys import (
    SHOWS_ON_WHEN_ALL_PLUGS_ARE_ON as ALL,
)
from custom_components.roleplug.settings_keys import SHOWS_ON_WHEN_ANY_PLUG_IS_ON as ANY
from custom_components.roleplug.switch_state import (
    SwitchState,
    plugs_on_and_off,
    plugs_that_can_be_switched,
    work_out_switch_state,
)

PLUG_A = "switch.plug_a"
PLUG_B = "switch.plug_b"
ON = "on"
OFF = "off"
UNAVAILABLE = "unavailable"
UNKNOWN = "unknown"
IN_SERVICE = True
OUT_OF_SERVICE = False


PLUG_C = "switch.plug_c"


def test_plugs_on_and_off_are_told_apart_and_offline_ones_left_out():
    states = {PLUG_A: ON, PLUG_B: OFF, PLUG_C: UNAVAILABLE}
    assert plugs_on_and_off(states, IN_SERVICE) == ([PLUG_A], [PLUG_B])


def test_out_of_service_no_plug_counts_as_on_or_off():
    assert plugs_on_and_off({PLUG_A: ON, PLUG_B: OFF}, OUT_OF_SERVICE) == ([], [])


def test_any_policy_is_on_when_one_plug_is_on():
    assert work_out_switch_state({PLUG_A: ON, PLUG_B: OFF}, ANY, IN_SERVICE) is SwitchState.ON


def test_any_policy_is_off_when_every_plug_is_off():
    assert work_out_switch_state({PLUG_A: OFF, PLUG_B: OFF}, ANY, IN_SERVICE) is SwitchState.OFF


def test_all_policy_is_off_until_every_plug_is_on():
    assert work_out_switch_state({PLUG_A: ON, PLUG_B: OFF}, ALL, IN_SERVICE) is SwitchState.OFF
    assert work_out_switch_state({PLUG_A: ON, PLUG_B: ON}, ALL, IN_SERVICE) is SwitchState.ON


def test_one_offline_plug_does_not_block_the_others():
    assert work_out_switch_state({PLUG_A: ON, PLUG_B: UNAVAILABLE}, ANY, IN_SERVICE) is SwitchState.ON
    assert work_out_switch_state({PLUG_A: ON, PLUG_B: UNAVAILABLE}, ALL, IN_SERVICE) is SwitchState.ON


def test_offline_plug_is_shown_as_offline_not_last_known_state():
    """A plug that was on and then went offline must not keep the switch showing on."""
    assert work_out_switch_state({PLUG_A: OFF, PLUG_B: UNAVAILABLE}, ANY, IN_SERVICE) is SwitchState.OFF


def test_all_plugs_offline_makes_switch_unavailable():
    assert work_out_switch_state({PLUG_A: UNAVAILABLE, PLUG_B: UNKNOWN}, ANY, IN_SERVICE) is SwitchState.UNAVAILABLE


def test_plug_not_reported_yet_counts_as_offline():
    assert work_out_switch_state({PLUG_A: None}, ANY, IN_SERVICE) is SwitchState.UNAVAILABLE


def test_switch_with_no_plugs_is_unavailable():
    assert work_out_switch_state({}, ANY, IN_SERVICE) is SwitchState.UNAVAILABLE


def test_out_of_service_switch_is_unavailable_whatever_its_plugs_say():
    assert work_out_switch_state({PLUG_A: ON}, ANY, OUT_OF_SERVICE) is SwitchState.UNAVAILABLE


def test_only_online_plugs_are_switched():
    assert plugs_that_can_be_switched({PLUG_A: ON, PLUG_B: UNAVAILABLE}) == [PLUG_A]
