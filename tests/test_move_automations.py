"""Behaviour tests for move_automations.py: pointing an automation at a virtual switch instead of its plug."""

from copy import deepcopy

import pytest

from custom_components.roleplug.move_automations import (
    Move,
    checks,
    point_at_switch,
    settings_passed_on,
    switches_a_plug,
)

PLUG_A, PLUG_B, LAMP = "switch.plug_a", "switch.plug_b", "light.lamp"
KNOWN_AS = "0123abcd"
PORCH = "switch.porch"
PORCH_LIGHT = "light.porch"
PLUGS = {PLUG_A: KNOWN_AS, PLUG_B: None}


def turn(verb: str, entities, domain: str = "switch") -> dict:
    return {"action": f"{domain}.{verb}", "target": {"entity_id": entities}}


def moved_action(action: dict, switch: str = PORCH) -> dict:
    [result] = point_at_switch({"actions": [action]}, PLUGS, switch).config["actions"]
    return result


def test_the_action_switches_the_virtual_switch_and_the_original_is_untouched():
    config = {"id": "1", "alias": "Dusk", "triggers": [{"trigger": "sun"}], "actions": [turn("turn_on", PLUG_A)]}
    before = deepcopy(config)
    moved = point_at_switch(config, PLUGS, PORCH)
    assert moved.config == {**before, "actions": [turn("turn_on", PORCH)]}
    assert (moved.moves, moved.still_used_in) == ([Move("turn_on", (PLUG_A,))], [])
    assert config == before


@pytest.mark.parametrize(
    ("now", "wanted"),
    [
        (turn("turn_off", [PLUG_A]), turn("turn_off", [PORCH])),
        (turn("toggle", [PLUG_A, PLUG_B, "switch.fan"]), turn("toggle", [PORCH, "switch.fan"])),
        (turn("turn_on", f"{PLUG_A}, switch.fan"), turn("turn_on", [PORCH, "switch.fan"])),
        ({"service": "switch.turn_on", "entity_id": PLUG_A}, {"service": "switch.turn_on", "entity_id": PORCH}),
        ({"service": "switch.turn_on", "data": {"entity_id": PLUG_A}}, {"service": "switch.turn_on", "data": {"entity_id": PORCH}}),
        ({**turn("turn_on", PLUG_A), "data": {}, "enabled": False}, {**turn("turn_on", PORCH), "data": {}, "enabled": False}),
    ],
)
def test_every_way_to_write_it(now, wanted):
    assert moved_action(now) == wanted


def test_a_virtual_switch_shown_as_a_light_gets_the_right_action():
    assert moved_action(turn("turn_on", PLUG_A), PORCH_LIGHT) == turn("turn_on", PORCH_LIGHT, "light")
    assert moved_action(turn("turn_on", [PLUG_A, "switch.fan"]), PORCH_LIGHT) == turn("turn_on", [PORCH_LIGHT, "switch.fan"], "homeassistant")
    assert moved_action(turn("turn_on", [PLUG_A, LAMP], "homeassistant")) == turn("turn_on", [PORCH, LAMP], "homeassistant")


DIMMER = "light.dimmer"
DIMMED = {**turn("turn_on", DIMMER, "light"), "data": {"brightness_pct": 40, "transition": 3}}


def moved_dimmer(action: dict, switch: str = PORCH_LIGHT, can_dim: bool = True, can_fade: bool = True):
    moved = point_at_switch({"actions": [action]}, {DIMMER: KNOWN_AS}, switch, settings_passed_on(can_dim, can_fade))
    return moved.config["actions"][0], moved.moves


def test_a_brightness_and_a_fade_go_along():
    settings = {"brightness_pct": 40, "transition": 3}
    assert moved_dimmer(DIMMED) == ({**turn("turn_on", PORCH_LIGHT, "light"), "data": settings}, [Move("turn_on", (DIMMER,), settings)])
    old_way = {"service": "light.turn_on", "data": {"entity_id": DIMMER, "brightness": 102}}
    assert moved_dimmer(old_way)[0] == {"service": "light.turn_on", "data": {"entity_id": PORCH_LIGHT, "brightness": 102}}
    by_device = {"device_id": "d1", "domain": "light", "type": "turn_on", "entity_id": KNOWN_AS, "brightness_pct": 40}
    assert moved_dimmer(by_device)[0] == {**turn("turn_on", PORCH_LIGHT, "light"), "data": {"brightness_pct": 40}}


@pytest.mark.parametrize(
    ("action", "switch"),
    [
        (DIMMED, {"can_dim": False}),
        (DIMMED, {"can_fade": False}),
        (DIMMED, {"switch": PORCH}),
        ({**DIMMED, "data": {"brightness_pct": 40, "color_name": "red"}}, {}),
        ({**DIMMED, "data": {"brightness_step_pct": 10}}, {}),
        ({**DIMMED, "data": "{{ settings }}"}, {}),
        ({**DIMMED, "target": {"entity_id": [DIMMER, "switch.fan"]}, "action": "homeassistant.turn_on"}, {}),
    ],
)
def test_an_action_with_settings_that_would_get_lost_stays(action, switch):
    assert moved_dimmer(action, **switch) == (action, [])


def test_an_action_picked_by_device():
    by_device = {"device_id": "d1", "domain": "switch", "type": "turn_on", "entity_id": KNOWN_AS, "alias": "Porch on"}
    assert moved_action(by_device) == {"alias": "Porch on", **turn("turn_on", PORCH)}


def test_steps_inside_steps():
    config = {
        "sequence": [
            {"choose": [{"conditions": [], "sequence": [turn("turn_on", PLUG_A)]}], "default": [turn("turn_off", PLUG_A)]},
            {"if": [], "then": turn("turn_on", PLUG_A), "else": [turn("turn_off", PLUG_A)]},
            {"repeat": {"count": 2, "sequence": [turn("turn_on", PLUG_A)]}},
            {"parallel": [{"sequence": [turn("turn_on", PLUG_A)]}, turn("turn_off", PLUG_A)]},
        ]
    }
    moved = point_at_switch(config, PLUGS, PORCH)
    assert [move.verb for move in moved.moves] == ["turn_on", "turn_off"] * 2 + ["turn_on"] * 2 + ["turn_off"]
    assert PLUG_A not in str(moved.config)


@pytest.mark.parametrize(
    ("config", "place"),
    [
        ({"triggers": [{"trigger": "state", "entity_id": PLUG_A}]}, "trigger"),
        ({"conditions": [{"condition": "state", "entity_id": PLUG_A, "state": "on"}]}, "condition"),
        ({"actions": [{"condition": "state", "entity_id": PLUG_A, "state": "on"}]}, "condition"),
        ({"actions": [{"if": "{{ is_state('switch.plug_a', 'on') }}", "then": []}]}, "condition"),
        ({"actions": [{"wait_for_trigger": [{"trigger": "state", "entity_id": PLUG_A}]}]}, "trigger"),
        ({"actions": [{**turn("turn_on", PLUG_A, "light"), "data": {"brightness_pct": 40}}]}, "action"),
        ({"actions": [{"action": "notify.phone", "data": {"message": "{{ states.switch.plug_a.state }}"}}]}, "action"),
        ({"actions": [turn("turn_on", "{{ 'switch.plug_a' }}")]}, "action"),
        ({"use_blueprint": {"path": "motion.yaml", "input": {"lamp": PLUG_A}}}, "blueprint"),
    ],
)
def test_everything_else_stays_and_is_pointed_out(config, place):
    moved = point_at_switch(config, PLUGS, PORCH)
    assert (moved.config, moved.moves, moved.still_used_in) == (config, [], [place])


def test_another_action_that_would_reach_the_whole_area_stays():
    """switch.turn_on for an area leaves its lights alone; homeassistant.turn_on wouldn't."""
    action = {"action": "switch.turn_on", "target": {"entity_id": PLUG_A, "area_id": "porch"}}
    assert moved_action(action, PORCH_LIGHT) == action
    assert moved_action(action)["target"]["entity_id"] == PORCH


def test_similar_names_and_descriptions_do_not_count():
    config = {"alias": "switch.plug_a at dusk", "triggers": [{"entity_id": "switch.plug_a_led"}, {"entity_id": "sensor.plug_a"}]}
    assert point_at_switch(config, PLUGS, PORCH).still_used_in == []


READS_IT = {"triggers": [{"trigger": "state", "entity_id": PLUG_A}], "conditions": [{"condition": "state", "entity_id": PLUG_A, "state": "on"}]}


@pytest.mark.parametrize(
    "action",
    [
        turn("turn_on", PORCH),
        {"action": "notify.phone", "data": {"message": "{{ states('switch.plug_a') }}"}},
        {"action": "homeassistant.update_entity", "target": {"entity_id": PLUG_A}},
        {"wait_for_trigger": [{"trigger": "state", "entity_id": PLUG_A}]},
        {"if": [{"condition": "state", "entity_id": PLUG_A, "state": "on"}], "then": [turn("turn_on", "switch.fan")]},
    ],
)
def test_only_reading_the_plug_is_not_switching_it(action):
    assert not switches_a_plug({**READS_IT, "actions": [action]}, PLUGS)


@pytest.mark.parametrize(
    "action",
    [
        turn("turn_on", PLUG_A),
        {"service": "switch.turn_on", "data": {"entity_id": [PLUG_A]}},
        {"service": "switch.turn_on", "data_template": {"entity_id": "{{ 'switch.plug_a' }}"}},
        {**turn("turn_on", PLUG_A, "light"), "data": {"brightness_pct": 40}},
        turn("set_percentage", PLUG_A, "fan"),
        {"action": "switch.turn_{{ 'on' }}", "target": {"entity_id": PLUG_A}},
        {"device_id": "d1", "domain": "switch", "type": "turn_off", "entity_id": KNOWN_AS},
        {"choose": [{"conditions": [], "sequence": [{"repeat": {"count": 2, "sequence": [turn("toggle", PLUG_A)]}}]}]},
    ],
)
def test_every_way_to_switch_the_plug_counts(action):
    assert switches_a_plug({"actions": [action]}, PLUGS)


def test_once_moved_it_no_longer_switches_the_plug():
    config = {**READS_IT, "actions": [turn("turn_on", PLUG_A)]}
    assert switches_a_plug(config, PLUGS)
    assert not switches_a_plug(point_at_switch(config, PLUGS, PORCH).config, PLUGS)


SCHEDULE = "switch.porch_automatic_schedule"
SCHEDULE_KNOWN_AS = "4567cdef"
IS_ON = {"condition": "state", "entity_id": SCHEDULE, "state": "on"}
IS_ON_TEMPLATE = f"{{{{ is_state('{SCHEDULE}', 'on') }}}}"


def checks_schedule(config: dict) -> bool:
    return checks(config, {SCHEDULE: SCHEDULE_KNOWN_AS})


@pytest.mark.parametrize(
    "config",
    [
        {"conditions": [IS_ON]},
        {"conditions": [{"condition": "and", "conditions": [IS_ON]}]},
        {"conditions": IS_ON_TEMPLATE},
        {"conditions": [{"condition": "device", "domain": "switch", "type": "is_on", "entity_id": SCHEDULE_KNOWN_AS}]},
        {"actions": [IS_ON, turn("turn_on", PORCH)]},
        {"actions": [{"if": [IS_ON], "then": [turn("turn_on", PORCH)]}]},
        {"actions": [{"choose": [{"conditions": [IS_ON], "sequence": [turn("turn_on", PORCH)]}]}]},
        {"actions": [{"action": f"switch.turn_{{{{ 'on' if is_state('{SCHEDULE}', 'on') else 'off' }}}}"}]},
        {"use_blueprint": {"path": "dusk.yaml", "input": {"only_while": SCHEDULE}}},
    ],
)
def test_every_way_to_check_the_schedule_counts(config):
    assert checks_schedule(config)


@pytest.mark.parametrize(
    "config",
    [
        {"triggers": [{"trigger": "state", "entity_id": SCHEDULE, "to": "on"}], "actions": [turn("turn_on", PORCH)]},
        {"actions": [turn("turn_off", [SCHEDULE, PORCH])]},
        {"description": f"Ignores {SCHEDULE}", "actions": [turn("turn_on", PORCH)]},
        {"conditions": [{"condition": "state", "entity_id": f"{SCHEDULE}_2", "state": "on"}]},
    ],
)
def test_starting_on_the_schedule_or_turning_it_off_is_not_checking_it(config):
    assert not checks_schedule(config)


def test_a_fade_alone_goes_along_with_a_switch_that_can_only_fade():
    fade = {**turn("turn_off", DIMMER, "light"), "data": {"transition": 3}}
    assert moved_dimmer(fade, can_dim=False)[0] == {**turn("turn_off", PORCH_LIGHT, "light"), "data": {"transition": 3}}


def test_an_action_picked_by_device_with_nothing_else_in_it_counts():
    by_device = {"device_id": "d1", "domain": "switch", "type": "turn_on", "entity_id": KNOWN_AS}
    assert moved_action(by_device) == turn("turn_on", PORCH)
    assert switches_a_plug({"actions": [by_device]}, PLUGS)
