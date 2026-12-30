"""Behaviour tests for schedule_check.py: making an automation check a virtual switch's Automatic schedule."""

from copy import deepcopy

import pytest

from custom_components.roleplug.move_automations import checks
from custom_components.roleplug.schedule_check import (
    ALREADY_CHECKS,
    EVERYTHING,
    FROM_A_BLUEPRINT,
    FROM_THERE,
    NOT_FOUND,
    ONLY_THE_ACTION,
    add_check,
)

PORCH, SCHEDULE = {"switch.porch": "0123abcd"}, {"switch.porch_automatic_schedule": "4567cdef"}
CHECK = {"condition": "state", "entity_id": "switch.porch_automatic_schedule", "state": "on"}
FAN = "switch.fan"
WAIT = {"delay": "00:05:00"}
TELL = {"action": "notify.phone", "data": {"message": "Done"}}


def turn(verb: str, entities="switch.porch") -> dict:
    return {"action": f"switch.{verb}", "target": {"entity_id": entities}}


ON, OFF = turn("turn_on"), turn("turn_off")


def added_to(config: dict):
    before = deepcopy(config)
    added = add_check(config, PORCH, SCHEDULE)
    assert config == before, "the original changed"
    if added.waits:
        assert checks(added.config, SCHEDULE), "or the page would still say it ignores the schedule"
    else:
        assert added.config == before
    return added


@pytest.mark.parametrize(
    ("now", "wanted"),
    [
        ({}, {"conditions": [CHECK]}),
        ({"conditions": []}, {"conditions": [CHECK]}),
        ({"conditions": [{"condition": "sun"}]}, {"conditions": [{"condition": "sun"}, CHECK]}),
        ({"condition": {"condition": "sun"}}, {"condition": [{"condition": "sun"}, CHECK]}),
        ({"conditions": "{{ true }}"}, {"conditions": ["{{ true }}", CHECK]}),
    ],
)
def test_all_it_does_is_switch_it_so_the_whole_automation_waits(now, wanted):
    added = added_to({"triggers": [], "actions": [ON], **now})
    assert (added.waits, added.also) == (EVERYTHING, [])
    assert added.config == {"triggers": [], "actions": [ON], **wanted}


def test_one_action_among_others_is_the_only_one_that_waits():
    added = added_to({"actions": [TELL, ON, turn("turn_on", FAN)]})
    assert added.config == {"actions": [TELL, {"if": [CHECK], "then": [ON]}, turn("turn_on", FAN)]}
    assert (added.waits, added.also) == (ONLY_THE_ACTION, [])
    assert added_to({"actions": [TELL, turn("turn_on", ["switch.porch", FAN])]}).also == [FAN]


def test_on_and_later_off_are_checked_once_so_it_never_stays_on():
    added = added_to({"actions": [ON, WAIT, TELL, OFF]})
    assert added.config == {"conditions": [CHECK], "actions": [ON, WAIT, TELL, OFF]}
    assert (added.waits, added.also) == (EVERYTHING, ["notify.phone"])
    added = added_to({"actions": [TELL, ON, WAIT, OFF, turn("turn_off", FAN)]})
    assert added.config == {"actions": [TELL, CHECK, ON, WAIT, OFF, turn("turn_off", FAN)]}
    assert (added.waits, added.also) == (FROM_THERE, [FAN])


def test_steps_inside_steps():
    choose = {"choose": [{"conditions": [], "sequence": [ON]}], "default": [OFF, {"scene": "scene.evening"}]}
    added = added_to({"actions": [choose]})
    assert (added.config, added.waits, added.also) == ({"conditions": [CHECK], "actions": [choose]}, EVERYTHING, ["scene.evening"])


def test_a_script_has_no_conditions_of_its_own_so_the_check_is_its_first_step():
    added = added_to({"sequence": [ON, WAIT, OFF]})
    assert (added.config, added.waits) == ({"sequence": [CHECK, ON, WAIT, OFF]}, EVERYTHING)


def test_the_older_ways_to_write_it():
    step = {"service": "switch.turn_on", "entity_id": "switch.porch"}
    assert added_to({"action": step}).config == {"action": step, "conditions": [CHECK]}
    by_device = {"device_id": "d1", "domain": "switch", "type": "turn_on", "entity_id": "0123abcd"}
    other = {**by_device, "entity_id": "89ab"}
    assert added_to({"actions": [by_device, TELL]}).waits == ONLY_THE_ACTION
    assert added_to({"actions": [by_device, other, by_device]}).also == ["89ab"]


@pytest.mark.parametrize(
    ("config", "why_not"),
    [
        ({"use_blueprint": {"path": "motion.yaml", "input": {"lamp": "switch.porch"}}}, FROM_A_BLUEPRINT),
        ({"conditions": [CHECK], "actions": [ON]}, ALREADY_CHECKS),
        ({"actions": [turn("turn_on", FAN)]}, NOT_FOUND),
        ({}, NOT_FOUND),
    ],
)
def test_nothing_to_add(config, why_not):
    added = added_to(config)
    assert (added.waits, added.why_not) == (None, why_not)
