"""In service by date: which day changes what.  (pure: no Home Assistant imports)

WHAT THIS DOES
    A virtual switch can have a first day, a last day, or both, every year:
        first day   it goes in service.
        last day    it goes out of service the day after.
    Only those days act, so In service can still be changed by hand in between.
    When dates are first set: with both, the switch is put in or out of service to
    match the range at once; one date alone has no range, so it waits for its day.
    Dates are kept as "MM-DD" (e.g. "12-01"); a missing one is None. With both,
    the range may run over New Year (1 December to 6 January).
    29 February: as a first day, it falls on 1 March in other years. As a last
    day, it's 28 February in other years, so the switch goes out on 1 March either way.
READS
    The dates and today's date.
WRITES
    Nothing. Returns answers.
"""

from datetime import date, timedelta
from typing import NamedTuple

DAYS_IN_MONTH = (31, 29, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31)
"""The most each month can have: 29 February counts (see above)."""
FIRST_MONTH = 1
LAST_MONTH = 12
FIRST_DAY = 1
FEBRUARY = 2
LEAP_DAY = 29
MARCH_FIRST = (3, 1)
FEBRUARY_28TH = (FEBRUARY, 28)
ONE_DAY = timedelta(days=1)
YEARS_TO_LOOK = 2
"""Enough to find the changes before and after today, even for a range over New Year."""


class Change(NamedTuple):
    """One day In service changes: on that day, in_service is what it becomes."""

    day: date
    in_service: bool


def month_and_day(text: str | None) -> tuple[int, int] | None:
    """ "12-01" -> (12, 1). None for anything that isn't a day of the year."""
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


def is_leap_day(month: int, day: int) -> bool:
    return (month, day) == (FEBRUARY, LEAP_DAY)


def has_leap_day(year: int) -> bool:
    return year % 4 == 0 and (year % 100 != 0 or year % 400 == 0)


def first_day_in(year: int, month: int, day: int) -> date:
    """The first day in a given year: 29 February falls on 1 March in years without it."""
    if is_leap_day(month, day) and not has_leap_day(year):
        month, day = MARCH_FIRST
    return date(year, month, day)


def last_day_in(year: int, month: int, day: int) -> date:
    """The last day in a given year: 29 February is 28 February in years without it."""
    if is_leap_day(month, day) and not has_leap_day(year):
        month, day = FEBRUARY_28TH
    return date(year, month, day)


def changes_in(year: int, starts: str | None, ends: str | None) -> list[Change]:
    """The changes that belong to this year's turn: going in, going out, or both."""
    first, last = month_and_day(starts), month_and_day(ends)
    changes = []
    if first:
        changes.append(Change(first_day_in(year, *first), True))
    if last:
        over_new_year = first is not None and last < first
        changes.append(Change(last_day_in(year + 1 if over_new_year else year, *last) + ONE_DAY, False))
    return changes


def every_change_near(today: date, starts: str | None, ends: str | None) -> list[Change]:
    """The changes from a couple of years before today to a couple after, in order."""
    return sorted(
        change
        for year in range(today.year - YEARS_TO_LOOK, today.year + YEARS_TO_LOOK + 1)
        for change in changes_in(year, starts, ends)
    )


def latest_change(today: date, starts: str | None, ends: str | None) -> Change | None:
    """The most recent change on or before today: what In service should have become last."""
    past = [change for change in every_change_near(today, starts, ends) if change.day <= today]
    return past[-1] if past else None


def next_change(today: date, starts: str | None, ends: str | None) -> Change | None:
    """The first change after today, to show on the switch's page."""
    coming = [change for change in every_change_near(today, starts, ends) if change.day > today]
    return coming[0] if coming else None


def change_due(today: date, starts: str | None, ends: str | None, made_on: date | None) -> Change | None:
    """The change to make now, or None.
    made_on: the day of the last change made for these dates; None when they were just set."""
    latest = latest_change(today, starts, ends)
    if latest is None:
        return None
    if made_on is None:
        return latest if starts and ends else None
    return latest if latest.day > made_on else None
