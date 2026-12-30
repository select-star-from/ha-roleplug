"""Energy this season: what a switch with dates used since its first day.  (pure: no Home Assistant imports)

WHAT THIS DOES
    A second count beside the energy total, which never starts again. This one starts from zero:
        on the first day of each season, or as soon as RolePlug sees it, if it was off that day.
        right away, when the dates (or energy tracking) are set during a season.
    It stops the day after the last day and keeps its number until the next season. In service going
    off and on by hand doesn't start it again. With only a first day, a season lasts until that day
    comes round again.
    When the dates are changed:
        today is still in the season   it carries on, whichever date was moved.
        today isn't in the new dates   it stops, and keeps its number until the next first day.
                                       Moved back so the same season goes on, it carries on.
        no first day any more          there's no season to count (device_contents.py removes it).
READS
    The dates, today's date, and power readings from virtual_switch.py.
WRITES
    Nothing. sensor.py saves what's needed to carry on after a restart.
"""

from datetime import date
from typing import Any, TypeGuard

from .power_monitoring import EnergyTotal
from .season_dates import every_change_near, latest_change

CARRIES_ON = "carries_on"
STOPS = "stops"
STARTS_AGAIN = "starts_again"
IS_REMOVED = "is_removed"

# What's saved for after a restart.
KILOWATT_HOURS = "kilowatt_hours"
COUNTED_FROM = "counted_from"
SEASON_STARTED = "season_started"
FIRST_DAY = "first_day"
COUNTING = "counting"


def has_seasons(starts: str | None) -> TypeGuard[str]:
    """A season needs a first day to start on."""
    return bool(starts)


def in_season(today: date, starts: str, ends: str | None) -> bool:
    latest = latest_change(today, starts, ends)
    return latest is not None and latest.in_service


def latest_first_day(today: date, starts: str, ends: str | None) -> date:
    return max(each.day for each in every_change_near(today, starts, ends) if each.in_service and each.day <= today)


class SeasonEnergy:
    """Kilowatt-hours in one season, and which season that is."""

    def __init__(self) -> None:
        self.total = EnergyTotal()
        self.counted_from: date | None = None
        """What people see. Later than the first day if it was set up halfway. None until the first season."""
        self.season_started: date | None = None
        """The first day of the season it belongs to."""
        self.first_day: str | None = None
        """The first day that was set then, such as "12-01", to notice that it was changed."""
        self.counting = False
        """Only during a season: used out of season, a switch doesn't add to the last one."""

    @property
    def kilowatt_hours(self) -> float | None:
        return None if self.counted_from is None else self.total.kilowatt_hours

    def to_save(self) -> dict[str, Any] | None:
        if self.counted_from is None or self.season_started is None:
            return None
        return {
            KILOWATT_HOURS: self.total.kilowatt_hours,
            COUNTED_FROM: self.counted_from.isoformat(),
            SEASON_STARTED: self.season_started.isoformat(),
            FIRST_DAY: self.first_day,
            COUNTING: self.counting,
        }

    def restore(self, saved: dict[str, Any]) -> None:
        self.total.restore(saved[KILOWATT_HOURS])
        self.counted_from = date.fromisoformat(saved[COUNTED_FROM])
        self.season_started = date.fromisoformat(saved[SEASON_STARTED])
        self.first_day = saved[FIRST_DAY]
        self.counting = saved[COUNTING]

    def what_happens(self, today: date, starts: str | None, ends: str | None) -> str:
        """To the count so far, today, with these dates."""
        if not has_seasons(starts):
            return IS_REMOVED
        if not in_season(today, starts, ends):
            return STOPS
        if self.season_started is None:
            return STARTS_AGAIN
        same_season = latest_first_day(today, starts, ends) <= self.season_started
        first_day_was_moved = self.counting and starts != self.first_day
        return CARRIES_ON if same_season or first_day_was_moved else STARTS_AGAIN

    def new_day(self, today: date, starts: str, ends: str | None, now: float) -> None:
        """At start-up, after a change to the dates, and every midnight: a season may have started or ended."""
        self.total.new_reading(None, now)  # up to here still belongs to how it was
        happens = self.what_happens(today, starts, ends)
        self.counting = happens != STOPS
        if not self.counting:
            return
        if happens == STARTS_AGAIN:
            self.total = EnergyTotal()
            self.counted_from = today
        self.season_started = latest_first_day(today, starts, ends)
        self.first_day = starts

    def new_reading(self, watts: float | None, now: float) -> None:
        self.total.new_reading(watts if self.counting else None, now)
