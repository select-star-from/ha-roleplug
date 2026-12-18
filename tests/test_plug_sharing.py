"""Behaviour tests for plug_sharing.py: several switches may share a plug, only one in service."""

from custom_components.virtual_switches.plug_sharing import (
    OtherSwitch,
    find_switch_holding_a_shared_plug,
    should_start_in_service,
    switches_sharing_plugs,
    switches_to_take_out_of_service,
)

LEDS = "switch.porch_leds"
TREE = "switch.tree"
DOG = "switch.dog"
CHRISTMAS = OtherSwitch(entry_id="christmas", name="Christmas Lights", plugs=[LEDS, TREE], in_service=True)
HALLOWEEN = OtherSwitch(entry_id="halloween", name="Halloween Lights", plugs=[LEDS], in_service=False)
DOG_LIGHTS = OtherSwitch(entry_id="dog", name="Light-up Dog", plugs=[DOG], in_service=True)
EVERYONE = [CHRISTMAS, HALLOWEEN, DOG_LIGHTS]


def test_switches_sharing_a_plug_are_listed():
    assert switches_sharing_plugs([LEDS], EVERYONE) == [CHRISTMAS, HALLOWEEN]


def test_switch_sharing_no_plug_is_not_listed():
    assert switches_sharing_plugs([TREE], [HALLOWEEN, DOG_LIGHTS]) == []


def test_in_service_switch_on_a_shared_plug_blocks_another_going_in_service():
    assert find_switch_holding_a_shared_plug([LEDS], EVERYONE) == (LEDS, CHRISTMAS)


def test_out_of_service_switches_do_not_block():
    assert find_switch_holding_a_shared_plug([LEDS], [HALLOWEEN]) is None


def test_switch_on_other_plugs_does_not_block():
    assert find_switch_holding_a_shared_plug([DOG + "_2"], EVERYONE) is None


def test_put_in_service_takes_out_every_in_service_switch_sharing_a_plug():
    assert switches_to_take_out_of_service([LEDS], EVERYONE) == [CHRISTMAS]


def test_put_in_service_leaves_switches_on_other_plugs_alone():
    assert DOG_LIGHTS not in switches_to_take_out_of_service([LEDS, TREE], EVERYONE)


def test_new_switch_sharing_an_in_service_plug_starts_out_of_service():
    assert should_start_in_service([LEDS], EVERYONE) is False


def test_new_switch_on_its_own_plugs_starts_in_service():
    assert should_start_in_service(["switch.new_plug"], EVERYONE) is True
