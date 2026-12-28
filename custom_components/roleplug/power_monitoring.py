"""The "running" rule and the energy total.  (pure: no Home Assistant imports)

WHAT THIS DOES
    RunningRule: an appliance is running once its power stays above a set number
    of watts for a set number of seconds. It stops running as soon as the power
    drops, or the reading is lost.
    EnergyTotal: adds up power over time into kilowatt-hours. The total belongs
    to the virtual switch, so swapping the plug or the sensor doesn't reset it.
    add_up_watts: several power sensors make one reading. A sensor with no reading
    counts as nothing, so one offline plug doesn't stop the readings from the rest.
    watts_to_count: only power used while the switch is in service counts as its
    running and energy, so of two switches sharing a plug, only one is running and
    only one counts the electricity.
READS
    Watt readings with the time they arrived (seconds, any steady clock).
WRITES
    Nothing. Returns answers.
"""

from math import isfinite

SECONDS_PER_HOUR = 3600
WATTS_PER_KILOWATT = 1000


def read_watts(sensor_state: str | float | None) -> float | None:
    """Turn a sensor's state into watts. Anything that isn't a number means "no reading".
    So do "nan" and "inf", which Python takes for numbers."""
    if sensor_state is None:
        return None
    try:
        watts = float(sensor_state)
    except (TypeError, ValueError):
        return None
    return watts if isfinite(watts) else None


def add_up_watts(readings: list[float | None]) -> float | None:
    """The total of the sensors that have a reading. "No reading" only if none of them has one."""
    known = [watts for watts in readings if watts is not None]
    return sum(known) if known else None


def watts_to_count(watts: float | None, in_service: bool) -> float | None:
    """The reading as Running and Energy should see it: out of service, there is nothing to count."""
    return watts if in_service else None


class RunningRule:
    """Is the appliance running? Above the threshold for long enough = yes."""

    def __init__(self, running_above_watts: float, running_for_seconds: float) -> None:
        self.running_above_watts = running_above_watts
        self.running_for_seconds = running_for_seconds
        self.above_threshold_since: float | None = None
        """When the power first went above the threshold; None while it's below or unknown."""

    def new_reading(self, watts: float | None, now: float) -> None:
        """Note a new power reading."""
        is_above_threshold = watts is not None and watts > self.running_above_watts
        if not is_above_threshold:
            self.above_threshold_since = None
        elif self.above_threshold_since is None:
            self.above_threshold_since = now

    def is_running(self, now: float) -> bool:
        """True once the power has stayed above the threshold for long enough."""
        if self.above_threshold_since is None:
            return False
        return now - self.above_threshold_since >= self.running_for_seconds

    def seconds_until_running(self, now: float) -> float | None:
        """How long until it counts as running if the power stays up; None if that won't happen
        or has already happened. The wiring uses this to check again without a new reading."""
        if self.above_threshold_since is None or self.is_running(now):
            return None
        return self.above_threshold_since + self.running_for_seconds - now


class EnergyTotal:
    """Kilowatt-hours used, counted from power readings.

    Each reading is assumed to hold until the next one arrives, which is how
    plugs report: they send a new reading when the power changes.
    """

    def __init__(self, carried_over_kilowatt_hours: float = 0.0) -> None:
        self.carried_over_kilowatt_hours = carried_over_kilowatt_hours
        """The total from before Home Assistant last started."""
        self.counted_since_start_up = 0.0
        self.last_watts: float | None = None
        self.last_reading_time: float | None = None

    @property
    def kilowatt_hours(self) -> float:
        """The running total."""
        return self.carried_over_kilowatt_hours + self.counted_since_start_up

    def restore(self, kilowatt_hours: float) -> None:
        """Bring back the total saved before a restart. Readings counted meanwhile are kept."""
        self.carried_over_kilowatt_hours = kilowatt_hours

    def new_reading(self, watts: float | None, now: float) -> None:
        """Add the energy used since the last reading, then remember this one.

        If either reading is missing we add nothing for that gap: better a small
        undercount than a guess.
        """
        if self.last_watts is not None and self.last_reading_time is not None:
            hours = (now - self.last_reading_time) / SECONDS_PER_HOUR
            self.counted_since_start_up += self.last_watts / WATTS_PER_KILOWATT * hours
        self.last_watts = watts
        self.last_reading_time = now
