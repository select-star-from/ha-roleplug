"""Energy this season: what a switch with dates used since its first day.  (pure: no Home Assistant imports)

WHAT THIS DOES
    A second count beside the energy total, which never starts again. This one starts from zero:
        on the first day of each season, or as soon as RolePlug sees it, if it was off that day.
        right away, when the dates (or energy tracking) are set during a season.
    It stops the day after the last day and keeps its number until the next season. In service going
    off and on by hand doesn't start it again, nor does changing the dates halfway.
    With only a first day, a season lasts until that day comes round again.
READS
    The dates, today's date, and power readings from virtual_switch.py.
WRITES
    Nothing. sensor.py saves the number and the day it counts from.
"""

from datetime import date

from .power_monitoring import EnergyTotal
from .season_dates import every_change_near, latest_change


def has_seasons(starts: str | None) -> bool:
    """A season needs a first day to start on."""
    return bool(starts)


def in_season(today: date, starts: str, ends: str | None) -> bool:
    return latest_change(today, starts, ends).in_service


def is_new_season(today: date, starts: str, ends: str | None, counted_from: date | None) -> bool:
    """Whether the count so far belongs to an earlier season (or there's none yet).
    Compared with the end of the last season, not with the first day: moving the first day of a
    season that's already being counted would otherwise throw its count away."""
    if counted_from is None:
        return True
    marks_the_turn = not ends  # with a last day, the end of the last season; without, the first day
    turns = [
        change.day
        for change in every_change_near(today, starts, ends)
        if change.day <= today and change.in_service == marks_the_turn
    ]
    return counted_from < turns[-1]


class SeasonEnergy:
    """Kilowatt-hours in one season, and the day they're counted from."""

    def __init__(self) -> None:
        self.total = EnergyTotal()
        self.counted_from: date | None = None
        """None until the first season."""
        self.counting = False
        """Only during a season: used out of season, a switch doesn't add to the last one."""

    @property
    def kilowatt_hours(self) -> float | None:
        return None if self.counted_from is None else self.total.kilowatt_hours

    def restore(self, kilowatt_hours: float, counted_from: date) -> None:
        self.total.restore(kilowatt_hours)
        self.counted_from = counted_from

    def new_day(self, today: date, starts: str, ends: str | None, now: float) -> None:
        """At start-up and every midnight: a season may have started or ended."""
        self.total.new_reading(None, now)  # up to here still belongs to how it was
        self.counting = in_season(today, starts, ends)
        if self.counting and is_new_season(today, starts, ends, self.counted_from):
            self.total = EnergyTotal()
            self.counted_from = today

    def new_reading(self, watts: float | None, now: float) -> None:
        self.total.new_reading(watts if self.counting else None, now)
