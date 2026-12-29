"""What the power sensors reported before now, for suggesting when something counts as running.

WHAT THIS DOES
    Asks Home Assistant's recorder for the sensors' past readings, and running_suggestion.py what
    they say. Both can take seconds, so neither holds up Home Assistant.
READS
    The recorder's history. It keeps about 10 days, unless someone changed that. A sensor left out
    of the recorder has none.
WRITES
    Nothing.
"""

from datetime import datetime, timedelta

from homeassistant.components.recorder import DOMAIN as RECORDER
from homeassistant.components.recorder.history import state_changes_during_period
from homeassistant.core import HomeAssistant
from homeassistant.helpers.recorder import get_instance
from homeassistant.util import dt as dt_util

from .power_monitoring import read_watts
from .running_suggestion import (
    NOT_ENOUGH_HISTORY,
    Reading,
    Suggestion,
    add_up_readings,
    suggest_running,
)

SHORTEST_PERIOD_DAYS = 1
USUAL_PERIOD_DAYS = 10
"""As long as Home Assistant keeps history by default."""
LONGEST_PERIOD_DAYS = 30


async def suggestion_from_history(hass: HomeAssistant, sensors: list[str], days: int) -> Suggestion | str:
    """Looks back this many days. A text says why there's no suggestion."""
    if RECORDER not in hass.config.components:
        return NOT_ENOUGH_HISTORY
    now = dt_util.utcnow()
    each_once = list(dict.fromkeys(sensors))
    readings = await get_instance(hass).async_add_executor_job(
        read_history, hass, each_once, now - timedelta(days=days), now
    )
    return await hass.async_add_executor_job(suggest_from_sensors, readings, now.timestamp())


def read_history(hass: HomeAssistant, sensors: list[str], start: datetime, end: datetime) -> list[list[Reading]]:
    """Each sensor's readings. Runs in one of the recorder's own threads."""
    return [
        [
            (state.last_updated_timestamp, read_watts(state.state))
            for state in state_changes_during_period(hass, start, end, sensor, no_attributes=True).get(sensor, [])
        ]
        for sensor in sensors
    ]


def suggest_from_sensors(sensors: list[list[Reading]], end: float) -> Suggestion | str:
    return suggest_running(add_up_readings(sensors), end)
