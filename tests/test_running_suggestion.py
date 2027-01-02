"""Behaviour tests for running_suggestion.py, on made-up appliances. A little noise makes them less
tidy than a drawing; the same noise every time, so a test never passes by luck."""

from itertools import pairwise
from random import Random

import pytest

from custom_components.roleplug.power_monitoring import RunningRule
from custom_components.roleplug.running_suggestion import (
    NO_CLEAR_GAP,
    NOT_ENOUGH_HISTORY,
    Suggestion,
    add_up_readings,
    highest_watts,
    round_watts,
    runs_by_the_rule,
    suggest_running,
)

START = 1_700_000_000.0
MINUTE, HOUR, DAY = 60, 3600, 86400


class History:
    """Readings as a plug sends them: one at least every half minute, and one at each change."""

    def __init__(self) -> None:
        self.readings = []
        self.now = START
        self.random = Random(1)

    def draw(self, watts: float | None, seconds: float, noise: float = 0.05) -> History:
        until = self.now + seconds
        while self.now < until:
            shown = None if watts is None else round(max(0, watts * self.random.uniform(1 - noise, 1 + noise)), 1)
            self.readings.append((self.now, shown))
            self.now = min(until, self.now + 30)
        return self

    def suggestion(self) -> Suggestion | str:
        return suggest_running(self.readings, self.now)


def washing_machine(standby: float = 1.2, washes: int = 4) -> History:
    """Heats, tumbles with short breaks, soaks for two minutes, spins; then nothing for two days."""
    history = History().draw(standby, 10 * HOUR)
    for _ in range(washes):
        history.draw(2000, 15 * MINUTE)
        for turn in range(100):
            history.draw(180, 12, noise=0.4).draw(4, 5)
            if turn == 50:
                history.draw(4, 2 * MINUTE)
        history.draw(35, MINUTE).draw(450, 8 * MINUTE, noise=0.3).draw(standby, 2 * DAY)
    return history


def dehumidifier(hours: int = 72) -> History:
    history = History()
    for hour in range(hours):
        history.draw(290, (20 + hour % 7) * MINUTE).draw(3, (35 + hour % 5) * MINUTE)
    return history


# ── Appliances ────────────────────────────────────────────────────────────
def test_a_washing_machine_runs_once_per_wash_in_spite_of_its_pauses():
    found = washing_machine().suggestion()
    assert 4 < found.running_above_watts < 35
    assert 2 * MINUTE < found.stopped_for_seconds <= 5 * MINUTE
    assert found.running_for_seconds == 5, "its short turns are part of a wash, not spikes"
    assert len(found.runs) == 4


def test_a_dehumidifier_runs_every_time_it_starts():
    found = dehumidifier().suggestion()
    assert 10 < found.running_above_watts < 200
    assert found.stopped_for_seconds == 0, "its idle times are real, not pauses"
    assert found.running_for_seconds == 5
    assert len(found.runs) == 72
    assert found.idle_watts == pytest.approx(3, abs=0.5)
    assert found.working_watts == pytest.approx(290, abs=15)


def test_a_dishwasher_is_not_only_running_while_it_heats():
    """Mostly it only pumps, at 60 W. The widest gap in watts is between that and heating."""
    history = History()
    for _ in range(5):
        history.draw(1, 22 * HOUR)
        for _ in range(4):
            history.draw(1900, 8 * MINUTE).draw(12, 9 * MINUTE).draw(60, 10 * MINUTE)
    found = history.draw(1, HOUR).suggestion()
    assert found.running_above_watts < 57
    assert len(found.runs) == 5


def test_using_it_twice_in_a_row_once_is_no_pause():
    history = History()
    for day in range(10):
        history.draw(0.4, 20 * HOUR).draw(2800, 3 * MINUTE)
        if day == 5:
            history.draw(0.4, 4 * MINUTE).draw(2800, 3 * MINUTE)
    found = history.draw(0.4, HOUR).suggestion()
    assert found.stopped_for_seconds == 0
    assert len(found.runs) == 11


def test_short_and_longer_pauses_in_the_same_wash_are_all_pauses():
    history = History()
    for _ in range(6):
        history.draw(1, 20 * HOUR)
        for _ in range(3):
            history.draw(150, 5 * MINUTE).draw(1, 4).draw(150, 5 * MINUTE).draw(1, 3 * MINUTE)
        history.draw(150, 5 * MINUTE)
    found = history.draw(1, HOUR).suggestion()
    assert 3 * MINUTE < found.stopped_for_seconds <= 5 * MINUTE
    assert len(found.runs) == 6


def test_something_that_always_draws_a_lot_rests_at_that():
    history = History()
    for _ in range(10):
        history.draw(90, 5 * HOUR).draw(600, HOUR)
    found = history.suggestion()
    assert 95 < found.running_above_watts < 570
    assert len(found.runs) == 10


def test_a_kettle_used_for_minutes_a_day_is_noticed():
    history = History()
    for _ in range(10):
        history.draw(0.4, 12 * HOUR, noise=1).draw(2800, 3 * MINUTE).draw(0.4, 12 * HOUR, noise=1)
    found = history.suggestion()
    assert 5 < found.running_above_watts < 2000
    assert len(found.runs) == 10


def test_standby_in_something_mostly_switched_off_is_not_working():
    """A television: off at the plug most of the day, now and then on standby, sometimes watched."""
    history = History()
    for _ in range(7):
        history.draw(0, 21 * HOUR).draw(10, 40 * MINUTE).draw(60, 2 * HOUR).draw(10, 20 * MINUTE)
    found = history.suggestion()
    assert 11 < found.running_above_watts < 57
    assert len(found.runs) == 7


def test_start_up_spikes_on_their_own_do_not_count():
    """It tries to start three times a day for 12 seconds; the real runs last 20 minutes."""
    history = History()
    for _ in range(12):
        history.draw(2, 5 * HOUR).draw(300, 12).draw(2, 3 * HOUR).draw(300, 20 * MINUTE)
    found = history.draw(2, 5 * HOUR).suggestion()
    assert 12 < found.running_for_seconds <= 30
    assert len(found.runs) == 12


def test_a_huge_spike_when_it_starts_does_not_hide_the_work():
    history = History()
    for _ in range(30):
        history.draw(1, 40 * MINUTE).draw(1200, 1).draw(80, 20 * MINUTE)
    found = history.suggestion()
    assert 1 < found.running_above_watts < 76
    assert len(found.runs) == 30


# ── No suggestion ─────────────────────────────────────────────────────────
def test_something_that_always_draws_about_the_same_has_no_clear_gap():
    assert History().draw(9, 5 * DAY, noise=0.3).suggestion() == NO_CLEAR_GAP


def test_something_that_draws_anything_in_between_has_no_clear_gap():
    history = History()
    for step in range(2000):
        history.draw(5 * 1.05 ** (step % 100), 2 * MINUTE)
    assert history.suggestion() == NO_CLEAR_GAP


def test_it_has_to_have_worked_for_a_while():
    assert History().draw(1, DAY).draw(900, 5).draw(1, DAY).suggestion() == NO_CLEAR_GAP


@pytest.mark.parametrize("history", [History(), History().draw(3, 20 * MINUTE).draw(300, 20 * MINUTE), History().draw(None, 5 * DAY)])
def test_too_little_history_says_so(history):
    assert history.suggestion() == NOT_ENOUGH_HISTORY


# ── Details ───────────────────────────────────────────────────────────────
def test_lost_readings_are_no_pause_and_no_idle_time():
    history = History()
    for _ in range(20):
        history.draw(290, 10 * MINUTE).draw(None, 20).draw(290, 10 * MINUTE).draw(3, 40 * MINUTE)
    assert history.suggestion().stopped_for_seconds == 0


def test_the_runs_are_those_of_the_running_rule():
    readings = [(0, 1), (100, 300), (200, 1), (230, 300), (300, 1), (1000, 300), (1003, 1)]
    assert runs_by_the_rule(RunningRule(20, 5, 60), readings, 2000) == [(105, 360)]
    assert runs_by_the_rule(RunningRule(20, 5, 0), readings, 2000) == [(105, 200), (235, 300)]
    assert runs_by_the_rule(RunningRule(20, 5, 0), [(0, 300)], 50) == [(5, 50)]


def test_several_sensors_are_added_up():
    first, second = [(0, 10), (20, None), (40, 30)], [(10, 5), (20, 7), (50, None)]
    assert add_up_readings([first, second]) == [(0, 10), (10, 15), (20, 7), (40, 37), (50, 30)]
    assert add_up_readings([[(0, 5), (10, None)]]) == [(0, 5), (10, None)]
    assert add_up_readings([]) == []


def test_the_graph_shows_the_highest_power_in_each_step():
    readings = [(5, 1), (12, 300), (13, 1), (30, None), (45, 7)]
    assert highest_watts(readings, 0, 60, 6) == [1, 300, 1, None, 7, 7]
    assert highest_watts([], 0, 60, 3) == [None, None, None]


def test_a_long_history_does_not_take_long():
    """A plug that reports every few seconds, for ten days."""
    random = Random(2)
    readings = [(START + 5 * index, random.uniform(200, 300) if index // 300 % 3 == 0 else random.uniform(1, 4)) for index in range(170_000)]
    found = suggest_running(readings, START + 10 * DAY)
    assert isinstance(found, Suggestion)
    assert all(end > start for start, end in found.runs)
    assert all(first[1] < second[0] for first, second in pairwise(found.runs))


@pytest.mark.parametrize(
    ("low", "high", "expected"),
    [(3, 290, 40), (10, 900, 110), (4, 30, 15), (60, 300, 140), (1200, 2900, 1900), (2, 6, 4), (1, 4, 2), (21, 24, 22)],
)
def test_the_number_of_watts_is_round_if_a_round_one_fits_in_between(low, high, expected):
    assert round_watts(low, high) == expected


@pytest.mark.parametrize(("idle_before", "idle_after"), [(10 * HOUR, 0), (0, 10 * HOUR)])
def test_one_use_with_pauses_is_enough_to_suggest_waiting_them_out(idle_before, idle_after):
    """Whether it was idle before or after it: that's how the pauses are known to be short."""
    history = History().draw(1, idle_before)
    for _ in range(3):
        history.draw(150, 20 * MINUTE).draw(1, 3 * MINUTE)
    found = history.draw(150, 20 * MINUTE).draw(1, idle_after).suggestion()
    assert 3 * MINUTE < found.stopped_for_seconds <= 5 * MINUTE
    assert len(found.runs) == 1


@pytest.mark.parametrize("times", [5, 10])
def test_short_spikes_are_no_work_however_many(times):
    """Five of 8 seconds are less than a minute of work; ten are more, but never for long enough."""
    history = History()
    for _ in range(times):
        history.draw(1, 5 * HOUR).draw(900, 8)
    assert history.draw(1, 5 * HOUR).suggestion() == NO_CLEAR_GAP


def test_the_graph_is_the_same_whenever_it_starts():
    readings = [(105, 1), (112, 300), (113, 1), (130, None), (145, 7)]
    assert highest_watts(readings, 100, 160, 6) == [1, 300, 1, None, 7, 7]
