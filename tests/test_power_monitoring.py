"""Behaviour tests for power_monitoring.py: the "running" rule and the energy total."""

import pytest

from custom_components.roleplug.power_monitoring import (
    EnergyTotal,
    RunningRule,
    add_up_watts,
    read_watts,
    watts_to_count,
)

RUNNING_ABOVE_WATTS = 20
RUNNING_FOR_SECONDS = 5
STANDBY_WATTS = 2
RUNNING_WATTS = 300
START = 1000.0
JUST_TOO_SOON = START + RUNNING_FOR_SECONDS - 1
LONG_ENOUGH = START + RUNNING_FOR_SECONDS
SECONDS_PER_HOUR = 3600
ONE_KILOWATT = 1000
TWO_HOURS = 2 * SECONDS_PER_HOUR


def make_rule(stopped_for_seconds=0):
    return RunningRule(running_above_watts=RUNNING_ABOVE_WATTS, running_for_seconds=RUNNING_FOR_SECONDS, stopped_for_seconds=stopped_for_seconds)


def test_standby_draw_is_not_running():
    rule = make_rule()
    rule.new_reading(STANDBY_WATTS, START)
    assert rule.is_running(LONG_ENOUGH) is False


def test_short_spike_does_not_count_as_running():
    rule = make_rule()
    rule.new_reading(RUNNING_WATTS, START)
    rule.new_reading(STANDBY_WATTS, JUST_TOO_SOON)
    assert rule.is_running(LONG_ENOUGH) is False


def test_steady_draw_above_threshold_counts_as_running_after_the_delay():
    rule = make_rule()
    rule.new_reading(RUNNING_WATTS, START)
    assert rule.is_running(JUST_TOO_SOON) is False
    assert rule.is_running(LONG_ENOUGH) is True


def test_power_that_goes_up_and_down_above_the_threshold_does_not_start_the_delay_again():
    """A pump or a computer never draws exactly the same."""
    rule = make_rule()
    rule.new_reading(RUNNING_WATTS, START)
    rule.new_reading(RUNNING_WATTS + 1, JUST_TOO_SOON)
    assert rule.is_running(LONG_ENOUGH) is True


def test_rule_says_when_to_check_again():
    """The wiring uses this to re-check once the delay has passed, even if no new reading arrives."""
    rule = make_rule()
    rule.new_reading(RUNNING_WATTS, START)
    assert rule.seconds_until_change(START) == RUNNING_FOR_SECONDS
    assert rule.seconds_until_change(LONG_ENOUGH) is None


def test_dropping_below_threshold_stops_running_at_once():
    rule = make_rule()
    rule.new_reading(RUNNING_WATTS, START)
    rule.new_reading(STANDBY_WATTS, LONG_ENOUGH + 1)
    assert rule.is_running(LONG_ENOUGH + 1) is False


STOPPED_FOR_SECONDS = 180
PAUSE = LONG_ENOUGH + 1
STILL_PAUSED = PAUSE + STOPPED_FOR_SECONDS - 1
PAUSED_TOO_LONG = PAUSE + STOPPED_FOR_SECONDS


def paused_rule():
    """Running, then low since PAUSE."""
    rule = make_rule(STOPPED_FOR_SECONDS)
    rule.new_reading(RUNNING_WATTS, START)
    rule.new_reading(STANDBY_WATTS, PAUSE)
    return rule


def test_a_pause_does_not_stop_running_until_it_lasts_long_enough():
    rule = paused_rule()
    assert rule.is_running(STILL_PAUSED) is True
    assert rule.seconds_until_change(PAUSE) == STOPPED_FOR_SECONDS
    assert rule.is_running(PAUSED_TOO_LONG) is False
    assert rule.seconds_until_change(PAUSED_TOO_LONG) is None


def test_more_low_readings_do_not_make_the_pause_start_again():
    rule = paused_rule()
    rule.new_reading(STANDBY_WATTS + 1, STILL_PAUSED)
    assert rule.is_running(PAUSED_TOO_LONG) is False


def test_power_back_within_the_pause_keeps_it_running():
    rule = paused_rule()
    rule.new_reading(RUNNING_WATTS, STILL_PAUSED)
    assert rule.is_running(STILL_PAUSED) is True
    assert rule.seconds_until_change(STILL_PAUSED) is None
    rule.new_reading(STANDBY_WATTS, PAUSED_TOO_LONG)  # a new pause, counted from now
    assert rule.is_running(PAUSED_TOO_LONG + STOPPED_FOR_SECONDS - 1) is True


def test_after_it_stopped_a_spike_is_too_short_to_count_again():
    rule = paused_rule()
    rule.new_reading(RUNNING_WATTS, PAUSED_TOO_LONG)
    assert rule.is_running(PAUSED_TOO_LONG + RUNNING_FOR_SECONDS - 1) is False
    assert rule.is_running(PAUSED_TOO_LONG + RUNNING_FOR_SECONDS) is True


def test_a_spike_that_never_counted_does_not_linger():
    rule = make_rule(STOPPED_FOR_SECONDS)
    rule.new_reading(RUNNING_WATTS, START)
    rule.new_reading(STANDBY_WATTS, JUST_TOO_SOON)
    assert rule.is_running(JUST_TOO_SOON) is False


def test_a_lost_reading_stops_it_at_once_even_during_a_pause():
    rule = paused_rule()
    rule.new_reading(None, PAUSE + 1)
    assert rule.is_running(PAUSE + 1) is False
    rule.new_reading(STANDBY_WATTS, PAUSE + 2)
    assert rule.is_running(PAUSE + 2) is False


def test_lost_reading_is_not_running():
    rule = make_rule()
    rule.new_reading(RUNNING_WATTS, START)
    rule.new_reading(None, LONG_ENOUGH)
    assert rule.is_running(LONG_ENOUGH) is False


def test_any_power_sensor_can_drive_running():
    """Readings arrive as text from any sensor entity; anything that isn't a number is "no reading"."""
    assert read_watts("123.4") == pytest.approx(123.4)
    assert read_watts("unavailable") is None
    assert read_watts(None) is None


PLUG_ONE_WATTS = 100
PLUG_TWO_WATTS = 50
NO_READING = None


@pytest.mark.parametrize("not_an_amount", ["nan", "inf", "-inf"])
def test_a_reading_that_is_no_amount_of_power_is_no_reading(not_an_amount):
    """Python reads these words as numbers. Added to the energy total, one would spoil it for good."""
    assert read_watts(not_an_amount) is None


def test_several_sensors_add_up():
    assert add_up_watts([PLUG_ONE_WATTS, PLUG_TWO_WATTS]) == PLUG_ONE_WATTS + PLUG_TWO_WATTS


def test_a_sensor_with_no_reading_counts_as_nothing_while_the_others_report():
    """One plug offline doesn't stop the readings from the rest."""
    assert add_up_watts([PLUG_ONE_WATTS, NO_READING]) == PLUG_ONE_WATTS


def test_no_sensor_reporting_is_no_reading():
    assert add_up_watts([NO_READING, NO_READING]) is None
    assert add_up_watts([]) is None


def test_energy_adds_up_power_over_time():
    total = EnergyTotal()
    total.new_reading(ONE_KILOWATT, START)
    total.new_reading(ONE_KILOWATT, START + TWO_HOURS)
    assert total.kilowatt_hours == pytest.approx(2.0)


def test_energy_carries_over_after_plug_swap():
    """The total belongs to the virtual switch, not the plug, so a new plug keeps counting on."""
    total = EnergyTotal(carried_over_kilowatt_hours=10.0)
    total.new_reading(ONE_KILOWATT, START)
    total.new_reading(0, START + SECONDS_PER_HOUR)
    assert total.kilowatt_hours == pytest.approx(11.0)


def test_energy_is_not_guessed_across_a_lost_reading():
    total = EnergyTotal()
    total.new_reading(ONE_KILOWATT, START)
    total.new_reading(None, START + SECONDS_PER_HOUR)
    total.new_reading(ONE_KILOWATT, START + TWO_HOURS)
    assert total.kilowatt_hours == pytest.approx(1.0)


def test_restored_total_is_added_to_what_was_counted_since_start_up():
    total = EnergyTotal()
    total.new_reading(ONE_KILOWATT, START)
    total.new_reading(ONE_KILOWATT, START + SECONDS_PER_HOUR)
    total.restore(5.0)
    assert total.kilowatt_hours == pytest.approx(6.0)


def test_power_counts_towards_running_and_energy_only_while_in_service():
    assert watts_to_count(ONE_KILOWATT, in_service=True) == ONE_KILOWATT
    assert watts_to_count(ONE_KILOWATT, in_service=False) is NO_READING
    assert watts_to_count(NO_READING, in_service=True) is NO_READING


def test_exactly_the_threshold_is_not_above_it():
    rule = RunningRule(running_above_watts=20, running_for_seconds=0, stopped_for_seconds=0)
    rule.new_reading(20, 0)
    assert not rule.is_running(0)
    rule.new_reading(20.1, 0)
    assert rule.is_running(0)
