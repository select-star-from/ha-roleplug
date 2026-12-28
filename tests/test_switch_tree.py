"""Behaviour tests for switch_tree.py: virtual switches assigned to virtual switches."""

from custom_components.roleplug.switch_tree import (
    SavedSwitch,
    chains_above,
    everything_inside,
    find_repeated_plug,
    groups_above,
    would_loop,
)

PORCH_PLUG = "switch.porch_plug"
TREE_PLUG = "light.tree"
GARDEN_PLUG = "switch.garden_plug"


def tree_of(*switches: SavedSwitch) -> dict[str, SavedSwitch]:
    return {switch.switch_id: switch for switch in switches}


PORCH = SavedSwitch("porch", "Porch Lights", [PORCH_PLUG], [])
TREE = SavedSwitch("tree", "Tree", [TREE_PLUG], [])
OUTDOOR = SavedSwitch("outdoor", "Outdoor", [GARDEN_PLUG], ["porch"])
CHRISTMAS = SavedSwitch("christmas", "Christmas", [], ["outdoor", "tree"])
DOWNSTAIRS = SavedSwitch("downstairs", "Downstairs", [], ["porch"])
EVERYTHING = tree_of(PORCH, TREE, OUTDOOR, CHRISTMAS, DOWNSTAIRS)
LOOP = tree_of(SavedSwitch("a", "A", [], ["b"]), SavedSwitch("b", "B", [], ["a"]))


def test_everything_inside_goes_all_the_way_down():
    assert everything_inside(EVERYTHING, "christmas") == ["outdoor", "porch", "tree"]
    assert everything_inside(EVERYTHING, "porch") == []


def test_groups_above_goes_all_the_way_up():
    assert set(groups_above(EVERYTHING, "porch")) == {"outdoor", "christmas", "downstairs"}
    assert groups_above(EVERYTHING, "christmas") == []


def test_a_deleted_switch_is_left_out():
    without_porch = {key: value for key, value in EVERYTHING.items() if key != "porch"}
    assert everything_inside(without_porch, "christmas") == ["outdoor", "tree"]


def test_a_switch_may_not_contain_itself():
    assert would_loop(EVERYTHING, "christmas", "christmas")
    assert would_loop(EVERYTHING, "outdoor", "christmas")
    assert would_loop(EVERYTHING, "porch", "christmas")


def test_a_switch_may_be_in_several_groups():
    assert not would_loop(EVERYTHING, "downstairs", "tree")
    assert not would_loop(EVERYTHING, "christmas", "porch")


def test_a_loop_saved_somehow_does_not_go_round_forever():
    assert everything_inside(LOOP, "a") == ["b", "a"]
    assert groups_above(LOOP, "a") == ["b", "a"]
    assert chains_above(LOOP, "a") == [["b"]]


def test_the_chains_above_start_at_the_top():
    assert sorted(chains_above(EVERYTHING, "porch")) == [["christmas", "outdoor"], ["downstairs"]]
    assert chains_above(EVERYTHING, "christmas") == []


def test_a_plug_may_not_be_in_a_group_and_in_a_switch_inside_it():
    christmas_with_the_porch_plug = {**EVERYTHING, "christmas": SavedSwitch("christmas", "Christmas", [PORCH_PLUG], ["outdoor", "tree"])}
    assert find_repeated_plug(christmas_with_the_porch_plug, "christmas") == (PORCH_PLUG, "christmas", "porch")
    assert find_repeated_plug(christmas_with_the_porch_plug, "porch") == (PORCH_PLUG, "christmas", "porch")
    assert find_repeated_plug(christmas_with_the_porch_plug, "outdoor") == (PORCH_PLUG, "christmas", "porch")
    assert find_repeated_plug(christmas_with_the_porch_plug, "downstairs") is None


def test_two_switches_in_a_group_may_share_a_plug():
    """Christmas Lights and Valentine's Lights share the LEDs, one in service at a time: that stays fine."""
    tree = tree_of(SavedSwitch("x", "X", [PORCH_PLUG], []), SavedSwitch("v", "V", [PORCH_PLUG], []), SavedSwitch("all", "All", [], ["x", "v"]))
    assert find_repeated_plug(tree, "all") is None
