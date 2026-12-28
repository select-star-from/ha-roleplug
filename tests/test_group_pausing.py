"""Behaviour tests for group_pausing.py: pausing a group pauses the switches in it."""

from custom_components.roleplug.group_pausing import (
    Schedule,
    question_before_pausing,
    turn_off,
    turn_on,
    work_out,
)

CHRISTMAS, OUTDOOR, TREE, PORCH = "christmas", "outdoor", "tree", "porch"
MEMBERS = {CHRISTMAS: [TREE, OUTDOOR], OUTDOOR: [PORCH], TREE: [], PORCH: []}
EVERYONE = set(MEMBERS)


def schedules(**changed: Schedule) -> dict[str, Schedule]:
    return {switch_id: changed.get(switch_id, Schedule()) for switch_id in MEMBERS}


def on_now(everyone: dict[str, Schedule], members=MEMBERS) -> set[str]:
    return {switch_id for switch_id in everyone if work_out(members, everyone).is_on(switch_id)}


def test_pausing_a_group_pauses_everything_in_it_at_any_depth():
    now = schedules()
    turn_off(MEMBERS, now, CHRISTMAS)
    assert on_now(now) == set()
    assert work_out(MEMBERS, now).paused_by[PORCH] == [OUTDOOR]


def test_unpausing_brings_each_back_to_its_own_setting():
    now = schedules(tree=Schedule(on_itself=False))
    turn_off(MEMBERS, now, CHRISTMAS)
    turn_on(MEMBERS, now, CHRISTMAS)
    assert on_now(now) == EVERYONE - {TREE}


def test_answering_no_pauses_only_the_group():
    now = schedules(christmas=Schedule(pause_switches=False))
    turn_off(MEMBERS, now, CHRISTMAS)
    assert on_now(now) == EVERYONE - {CHRISTMAS}


def test_a_group_inside_keeps_its_own_answer():
    now = schedules(outdoor=Schedule(pause_switches=False))
    turn_off(MEMBERS, now, CHRISTMAS)
    assert on_now(now) == {PORCH}


def test_one_switch_can_run_while_its_group_is_paused():
    now = schedules()
    turn_off(MEMBERS, now, CHRISTMAS)
    turn_on(MEMBERS, now, TREE)
    assert on_now(now) == {TREE}
    answer = work_out(MEMBERS, now)
    assert answer.running_although_paused(TREE) == [CHRISTMAS]
    assert answer.running_on_their_own(CHRISTMAS) == [TREE]


def test_turning_a_group_inside_back_on_brings_its_switches_along():
    now = schedules()
    turn_off(MEMBERS, now, CHRISTMAS)
    turn_on(MEMBERS, now, OUTDOOR)
    assert on_now(now) == {OUTDOOR, PORCH}


def test_never_answered_the_group_wins_next_time():
    now = schedules()
    turn_off(MEMBERS, now, CHRISTMAS)
    turn_on(MEMBERS, now, TREE)
    turn_on(MEMBERS, now, CHRISTMAS)
    turn_off(MEMBERS, now, CHRISTMAS)
    assert on_now(now) == set()


def test_answered_no_it_keeps_running_next_time_too():
    now = schedules(christmas=Schedule(pause_exceptions=False))
    turn_off(MEMBERS, now, CHRISTMAS)
    turn_on(MEMBERS, now, TREE)
    turn_on(MEMBERS, now, CHRISTMAS)
    turn_off(MEMBERS, now, CHRISTMAS)
    assert on_now(now) == {TREE}


def test_the_answer_covers_exceptions_deeper_down():
    now = schedules()
    turn_off(MEMBERS, now, CHRISTMAS)
    turn_on(MEMBERS, now, PORCH)
    turn_on(MEMBERS, now, CHRISTMAS)
    turn_off(MEMBERS, now, CHRISTMAS)
    assert on_now(now) == set()


def test_pausing_a_group_that_is_paused_already_leaves_exceptions_alone():
    now = schedules()
    turn_off(MEMBERS, now, CHRISTMAS)
    turn_on(MEMBERS, now, TREE)
    turn_off(MEMBERS, now, CHRISTMAS)
    assert on_now(now) == {TREE}


def test_turning_the_exception_off_ends_it():
    now = schedules()
    turn_off(MEMBERS, now, CHRISTMAS)
    turn_on(MEMBERS, now, TREE)
    turn_off(MEMBERS, now, TREE)
    turn_on(MEMBERS, now, CHRISTMAS)
    assert on_now(now) == EVERYONE - {TREE}
    turn_on(MEMBERS, now, TREE)
    assert on_now(now) == EVERYONE
    assert not work_out(MEMBERS, now).running_although_paused(TREE)


def test_a_switch_in_two_groups_is_paused_by_either():
    members = {**MEMBERS, "downstairs": [TREE]}
    now = {**schedules(), "downstairs": Schedule()}
    turn_off(members, now, CHRISTMAS)
    turn_off(members, now, "downstairs")
    turn_on(members, now, CHRISTMAS)
    assert work_out(members, now).paused_by[TREE] == ["downstairs"]
    turn_on(members, now, "downstairs")
    assert TREE in on_now(now, members)


def test_a_loop_ends_and_can_be_turned_back_on():
    members = {"a": ["b"], "b": ["a"]}
    now = {"a": Schedule(), "b": Schedule()}
    turn_off(members, now, "a")
    assert on_now(now, members) == set()
    turn_on(members, now, "a")
    assert on_now(now, members) == {"a", "b"}


def test_the_question_names_who_would_be_paused_and_who_runs_on_its_own():
    now = schedules()
    turn_off(MEMBERS, now, CHRISTMAS)
    turn_on(MEMBERS, now, TREE)
    turn_on(MEMBERS, now, CHRISTMAS)
    question = question_before_pausing(MEMBERS, now, CHRISTMAS)
    assert (question.would_pause, question.on_their_own) == ([OUTDOOR, PORCH], [TREE])
    assert on_now(now) == EVERYONE  # asking changes nothing


def test_the_question_leaves_out_switches_paused_already():
    now = schedules(tree=Schedule(on_itself=False))
    assert question_before_pausing(MEMBERS, now, CHRISTMAS).would_pause == [OUTDOOR, PORCH]
