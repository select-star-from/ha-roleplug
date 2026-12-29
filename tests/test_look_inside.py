"""Behaviour tests for look_inside.py: the real plugs behind what's assigned, each one once."""

from custom_components.roleplug.look_inside import look_inside, ways_to_plugs

PORCH = "switch.porch_plug"
TREE = "light.tree"
GARDEN = "switch.garden_plug"
OUTDOOR = "switch.outdoor_group"
EVERYTHING = "switch.everything_group"
CHRISTMAS = "switch.christmas"


def inside_of(groups: dict[str, list[str]]):
    """How look_inside asks: a group's members, or None for a real plug."""
    return groups.get


def test_a_plug_on_its_own_is_itself():
    found = look_inside([PORCH, TREE], inside_of({}))
    assert found.real_plugs == [PORCH, TREE]
    assert found.looked_inside == []


def test_a_group_is_replaced_by_its_plugs():
    found = look_inside([OUTDOOR, TREE], inside_of({OUTDOOR: [PORCH, GARDEN]}))
    assert found.real_plugs == [PORCH, GARDEN, TREE]
    assert found.looked_inside == [OUTDOOR]


def test_groups_inside_groups_are_looked_inside_too():
    found = look_inside([EVERYTHING], inside_of({EVERYTHING: [OUTDOOR, TREE], OUTDOOR: [PORCH]}))
    assert found.real_plugs == [PORCH, TREE]
    assert found.looked_inside == [EVERYTHING, OUTDOOR]


def test_a_plug_reached_twice_counts_once():
    found = look_inside([PORCH, OUTDOOR, EVERYTHING], inside_of({OUTDOOR: [PORCH, GARDEN], EVERYTHING: [GARDEN, OUTDOOR]}))
    assert found.real_plugs == [PORCH, GARDEN]


def test_a_loop_ends_with_every_plug_found_once():
    found = look_inside([OUTDOOR], inside_of({OUTDOOR: [PORCH, CHRISTMAS], CHRISTMAS: [OUTDOOR]}))
    assert found.real_plugs == [PORCH]
    assert found.looked_inside == [OUTDOOR, CHRISTMAS]


def test_an_empty_group_has_no_plugs():
    assert look_inside([OUTDOOR], inside_of({OUTDOOR: []})).real_plugs == []


def test_the_way_to_a_plug_names_every_group_on_it():
    groups = {EVERYTHING: [OUTDOOR, TREE], OUTDOOR: [PORCH]}
    assert ways_to_plugs([GARDEN, EVERYTHING], groups.get) == {GARDEN: [], TREE: [EVERYTHING], PORCH: [EVERYTHING, OUTDOOR]}


def test_the_shortest_way_is_shown():
    groups = {EVERYTHING: [OUTDOOR], OUTDOOR: [PORCH]}
    assert ways_to_plugs([EVERYTHING, OUTDOOR, PORCH], groups.get) == {PORCH: []}
    assert ways_to_plugs([EVERYTHING, OUTDOOR], groups.get) == {PORCH: [OUTDOOR]}


def test_ways_end_in_a_loop_too():
    groups = {OUTDOOR: [CHRISTMAS], CHRISTMAS: [OUTDOOR, PORCH]}
    assert ways_to_plugs([OUTDOOR], groups.get) == {PORCH: [OUTDOOR, CHRISTMAS]}
