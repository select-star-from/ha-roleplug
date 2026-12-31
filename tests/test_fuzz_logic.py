"""Fuzz tests: the logic files, given lots of made-up input, still keep their promises.

Each test states something that must always be true, and Hypothesis looks for input that breaks it.
When it finds some, it prints the shortest example. Fix that, and keep the example as a test of its
own in the file for that logic.
"""

import math
from datetime import date

from hypothesis import given, settings
from hypothesis import strategies as made_up

from custom_components.roleplug.look_inside import look_inside
from custom_components.roleplug.power_monitoring import (
    EnergyTotal,
    add_up_watts,
    read_watts,
)
from custom_components.roleplug.powercalc_sensors import (
    PowercalcSensor,
    added_up_twice,
    counted_by_energy_sensor,
    estimate_for_plug,
    totals_including,
)
from custom_components.roleplug.season_dates import (
    as_text,
    change_due,
    latest_change,
    month_and_day,
)
from custom_components.roleplug.setup_checks import check_basics, check_season
from custom_components.roleplug.switch_tree import (
    SavedSwitch,
    chains_above,
    everything_inside,
    find_repeated_plug,
    would_loop,
)

EXAMPLES = 200
"""Per test. Enough to find the "nan" reading every time, and still quick."""
MOST_WATTS = 5000
SECONDS_BETWEEN_READINGS = 60.0
SWITCHES = "abcde"
LEAP_YEAR = 2028

always = settings(max_examples=EXAMPLES, deadline=None)  # no time limit per example: a busy computer isn't a mistake

switch = made_up.sampled_from(SWITCHES)
# Which switches are in which, loops included.
members = made_up.fixed_dictionaries({each: made_up.lists(switch, unique=True) for each in SWITCHES})
power = made_up.floats(0, MOST_WATTS).map(str)
# Letters only: a made-up "-5" would be a real reading, and giving power back does lower the total.
words = made_up.text("abcdefinxyABCDEFINXY ")
sensor_state = made_up.one_of(made_up.none(), power, words, made_up.sampled_from(["nan", "inf", "-inf", "unavailable"]))
any_day = made_up.dates(date(LEAP_YEAR, 1, 1), date(LEAP_YEAR, 12, 31)).map(lambda day: as_text(day.month, day.day))

# What another integration saved: usually as expected, but it can be anything.
plug_or_sensor = made_up.sampled_from(["switch.a", "sensor.own", "sensor.dummy"])
anything = plug_or_sensor | made_up.text() | made_up.sampled_from([None, True, 5, 0.5, ["switch.a"], [], {"id": "switch.a"}, {}])
saved_by_powercalc = made_up.dictionaries(
    made_up.sampled_from(["entity_id", "appliance_power_sensor", "fixed", "linear", "playbook"]), anything
)
powercalc_sensor = made_up.builds(
    PowercalcSensor,
    entity_id=made_up.sampled_from(["sensor.x", "sensor.y", "sensor.z"]),
    own_id=made_up.sampled_from(["setup_total", "setup_total_energy", "pc", "pc_energy"]) | made_up.text(),
    setup_id=made_up.sampled_from([None, "setup"]),
    setup=saved_by_powercalc,
)


def tree_of(inside: dict[str, list[str]]):
    return {each: SavedSwitch(each, each, [f"switch.plug_{each}"], inside[each]) for each in inside}


# ── Power and energy ──────────────────────────────────────────────────────
@always
@given(made_up.lists(made_up.lists(sensor_state)))
def test_the_energy_total_is_always_a_number_that_never_goes_down(readings):
    total = EnergyTotal()
    before = total.kilowatt_hours
    for count, sensors in enumerate(readings):
        total.new_reading(add_up_watts([read_watts(each) for each in sensors]), count * SECONDS_BETWEEN_READINGS)
        assert math.isfinite(total.kilowatt_hours)
        assert total.kilowatt_hours >= before
        before = total.kilowatt_hours


# ── Groups and switches in switches ───────────────────────────────────────
@always
@given(made_up.lists(switch), made_up.dictionaries(switch, made_up.lists(switch)))
def test_each_real_plug_is_found_once_whatever_loops_there_are(assigned, groups):
    found = look_inside(assigned, groups.get).real_plugs
    assert len(found) == len(set(found))
    assert not set(found) & set(groups)


@always
@given(members, switch, switch)
def test_a_switch_is_offered_only_if_assigning_it_makes_no_loop(inside, group, added):
    tree = tree_of(inside)
    chains_above(tree, group)  # these two have to come to an end
    find_repeated_plug(tree, group)
    if group not in everything_inside(tree, group):
        after = tree_of({**inside, group: [*inside[group], added]})
        assert would_loop(tree, group, added) == (group in everything_inside(after, group))


# ── What Powercalc saved ──────────────────────────────────────────────────
@always
@given(made_up.lists(powercalc_sensor, unique_by=lambda sensor: sensor.entity_id), powercalc_sensor)
def test_whatever_powercalc_saved_there_is_an_answer(sensors, energy):
    known = {each.entity_id for each in sensors}
    chosen = ["sensor.own", *known]
    assert set(estimate_for_plug("switch.a", sensors)) <= known
    assert set(totals_including(["sensor.own"], sensors)) <= known
    assert all(isinstance(each, str) for each in counted_by_energy_sensor(energy, sensors))
    assert set(added_up_twice(chosen, sensors, {"switch.a": ["sensor.own"]})) <= set(chosen)


# ── Dates and text ────────────────────────────────────────────────────────
@always
@given(made_up.dates(date(2020, 1, 1), date(2040, 12, 31)), any_day, any_day)
def test_a_season_change_is_never_early_and_never_made_twice(today, starts, ends):
    latest = latest_change(today, starts, ends)
    assert latest.day <= today
    assert change_due(today, starts, ends, latest.day) is None


@always
@given(made_up.text(), made_up.text())
def test_any_text_can_be_checked(first, second):
    check_basics(first, [second])
    check_season(first, second)
    month_and_day(first)
