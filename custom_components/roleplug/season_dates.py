"""In service by date: which day changes what.  (pure: no Home Assistant imports)

WHAT THIS DOES
    A virtual switch can have a yearly date range, such as 1 December to 6 January.
    On the first day it goes in service; the day after the last day it goes out.
    Only those two days act, so In service can still be changed by hand in between.
    Dates are kept as "MM-DD" (e.g. "12-01"). A range may run over New Year.
    29 February isn't offered: it would only happen one year in four.
READS
    The two dates and today's date.
WRITES
    Nothing. Returns answers.
"""

from datetime import date, timedelta
from typing import NamedTuple

DAYS_IN_MONTH = (31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31)
"""In a year without 29 February, the only kind the range is checked against."""
FIRST_MONTH = 1
LAST_MONTH = 12
FIRST_DAY = 1
ONE_DAY = timedelta(days=1)
YEARS_TO_LOOK_BACK = 2
"""Enough to find the latest change, even for a range that runs over New Year."""


class Change(NamedTuple):
    """One day In service changes: on that day, in_service is what it becomes."""

    day: date
    in_service: bool


def month_and_day(text: str) -> tuple[int, int] | None:
    """ "12-01" -> (12, 1). None for anything that isn't a real day of the year."""
    try:
        month_text, day_text = text.split("-")
        month, day = int(month_text), int(day_text)
    except (AttributeError, ValueError):
        return None
    if not FIRST_MONTH <= month <= LAST_MONTH or not FIRST_DAY <= day <= DAYS_IN_MONTH[month - 1]:
        return None
    return month, day


def as_text(month: int, day: int) -> str:
    """(12, 1) -> "12-01", the way it's saved."""
    return f"{month:02d}-{day:02d}"


def changes_in(year: int, starts: str, ends: str) -> list[Change]:
    """The two changes of the range that starts in this year."""
    start_month, start_day = month_and_day(starts)
    end_month, end_day = month_and_day(ends)
    first_day = date(year, start_month, start_day)
    over_new_year = (end_month, end_day) < (start_month, start_day)
    last_day = date(year + 1 if over_new_year else year, end_month, end_day)
    return [Change(first_day, True), Change(last_day + ONE_DAY, False)]


def latest_change(today: date, starts: str, ends: str) -> Change:
    """The most recent change on or before today: what In service should have become last."""
    candidates = [
        change
        for year in range(today.year - YEARS_TO_LOOK_BACK, today.year + 1)
        for change in changes_in(year, starts, ends)
        if change.day <= today
    ]
    return max(candidates)


def change_due(today: date, starts: str, ends: str, made_on: date | None) -> Change | None:
    """The change to make now, or None if the latest one was already made.
    made_on: the day of the last change made for these dates (None: none yet)."""
    latest = latest_change(today, starts, ends)
    return latest if made_on is None or latest.day > made_on else None
