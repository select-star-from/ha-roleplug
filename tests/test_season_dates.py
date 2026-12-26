"""Tests for season_dates.py: in service by date, every year."""

from datetime import date

from custom_components.roleplug.season_dates import Change, as_text, change_due, latest_change, month_and_day

CHRISTMAS_STARTS = "12-01"
CHRISTMAS_ENDS = "01-06"
SUMMER_STARTS = "06-01"
SUMMER_ENDS = "08-31"
YEAR = 2026
NEXT_YEAR = YEAR + 1
JANUARY, FEBRUARY, JUNE, SEPTEMBER, OCTOBER, NOVEMBER, DECEMBER = 1, 2, 6, 9, 10, 11, 12
FIRST, SIXTH, SEVENTH, FOURTEENTH, TWENTIETH, LAST_OF_OCTOBER = 1, 6, 7, 14, 20, 31
ONE_DAY_ONLY = "10-31"


def test_dates_are_read_and_written_as_month_and_day():
    assert month_and_day(CHRISTMAS_STARTS) == (DECEMBER, FIRST)
    assert as_text(DECEMBER, FIRST) == CHRISTMAS_STARTS


def test_days_that_dont_exist_are_refused():
    for not_a_day in ("02-29", "04-31", "13-01", "00-10", "12", "december", None):
        assert month_and_day(not_a_day) is None


def test_in_the_middle_of_the_range_the_latest_change_was_its_first_day():
    assert latest_change(date(YEAR, DECEMBER, TWENTIETH), CHRISTMAS_STARTS, CHRISTMAS_ENDS) == Change(date(YEAR, DECEMBER, FIRST), True)


def test_a_range_over_new_year_is_still_in_service_in_january():
    assert latest_change(date(NEXT_YEAR, JANUARY, SIXTH), CHRISTMAS_STARTS, CHRISTMAS_ENDS) == Change(date(YEAR, DECEMBER, FIRST), True)


def test_the_day_after_the_last_day_it_goes_out_of_service():
    assert latest_change(date(NEXT_YEAR, JANUARY, SEVENTH), CHRISTMAS_STARTS, CHRISTMAS_ENDS) == Change(date(NEXT_YEAR, JANUARY, SEVENTH), False)


def test_outside_the_range_the_latest_change_was_going_out():
    assert latest_change(date(YEAR, FEBRUARY, FOURTEENTH), SUMMER_STARTS, SUMMER_ENDS) == Change(date(YEAR - 1, SEPTEMBER, FIRST), False)


def test_on_the_first_day_it_goes_in_service():
    assert latest_change(date(YEAR, JUNE, FIRST), SUMMER_STARTS, SUMMER_ENDS) == Change(date(YEAR, JUNE, FIRST), True)


def test_a_range_of_one_day():
    assert latest_change(date(YEAR, OCTOBER, LAST_OF_OCTOBER), ONE_DAY_ONLY, ONE_DAY_ONLY) == Change(date(YEAR, 10, 31), True)
    assert latest_change(date(YEAR, NOVEMBER, FIRST), ONE_DAY_ONLY, ONE_DAY_ONLY) == Change(date(YEAR, 11, 1), False)


# ── Which change is due ───────────────────────────────────────────────────
def test_a_change_not_yet_made_is_due():
    today = date(YEAR, DECEMBER, TWENTIETH)
    assert change_due(today, CHRISTMAS_STARTS, CHRISTMAS_ENDS, made_on=None) == Change(date(YEAR, DECEMBER, FIRST), True)


def test_a_change_already_made_is_not_made_again():
    """So turning In service off by hand mid-season sticks, even after a restart."""
    today = date(YEAR, DECEMBER, TWENTIETH)
    assert change_due(today, CHRISTMAS_STARTS, CHRISTMAS_ENDS, made_on=date(YEAR, DECEMBER, FIRST)) is None


def test_the_next_change_is_due_once_its_day_comes():
    today = date(NEXT_YEAR, JANUARY, SEVENTH)
    assert change_due(today, CHRISTMAS_STARTS, CHRISTMAS_ENDS, made_on=date(YEAR, DECEMBER, FIRST)) == Change(today, False)
