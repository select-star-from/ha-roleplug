"""What the power sensors reported before now, for suggesting when something counts as running.

WHAT THIS DOES
    Asks Home Assistant's recorder for the sensors' past readings, and running_suggestion.py what
    they say, with the readings themselves for a graph. Both can take seconds, so neither holds up Home Assistant.
READS
    The recorder's history. It keeps about 10 days, unless someone changed that. A sensor left out
    of the recorder has none.
WRITES
    Nothing.
"""

from dataclasses import dataclass
from datetime import datetime, timedelta

from homeassistant.components.recorder import DOMAIN as RECORDER
from homeassistant.components.recorder.history import state_changes_during_period
from homeassistant.core import HomeAssistant
from homeassistant.helpers.recorder import get_instance
from homeassistant.util import dt as dt_util

from .power_monitoring import read_watts
from .running_suggestion import (
    Reading,
    Suggestion,
    add_up_readings,
    highest_watts,
    suggest_running,
)

SHORTEST_PERIOD_DAYS = 1
USUAL_PERIOD_DAYS = 10
"""As long as Home Assistant keeps history by default."""
LONGEST_PERIOD_DAYS = 30
STEPS_IN_GRAPH = 240
"""As many as a phone can show. An hour each, for ten days."""


@dataclass(frozen=True)
class PowerSoFar:
    suggestion: Suggestion | None
    why_not: str | None
    """Why there's no suggestion."""
    start: float
    end: float
    watts: list[float | None]
    """The highest in each step from start to end."""


async def power_so_far(hass: HomeAssistant, sensors: list[str], days: int) -> PowerSoFar:
    """Looks back this many days."""
    now = dt_util.utcnow()
    start = now - timedelta(days=days)
    if RECORDER not in hass.config.components:
        return look_at([], start.timestamp(), now.timestamp())
    each_once = list(dict.fromkeys(sensors))
    readings = await get_instance(hass).async_add_executor_job(
        read_history, hass, each_once, start, now
    )
    return await hass.async_add_executor_job(look_at, readings, start.timestamp(), now.timestamp())


def read_history(hass: HomeAssistant, sensors: list[str], start: datetime, end: datetime) -> list[list[Reading]]:
    """Each sensor's readings. Runs in one of the recorder's own threads."""
    return [
        [
            (state.last_updated_timestamp, read_watts(state.state))
            for state in state_changes_during_period(hass, start, end, sensor, no_attributes=True).get(sensor, [])
        ]
        for sensor in sensors
    ]


def look_at(sensors: list[list[Reading]], start: float, end: float) -> PowerSoFar:
    readings = add_up_readings(sensors)
    found = suggest_running(readings, end)
    has_suggestion = isinstance(found, Suggestion)
    return PowerSoFar(
        suggestion=found if has_suggestion else None,
        why_not=None if has_suggestion else found,
        start=start,
        end=end,
        watts=highest_watts(readings, start, end, STEPS_IN_GRAPH),
    )
