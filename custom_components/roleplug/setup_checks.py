"""Guardrails for the setup forms.  (pure: no Home Assistant imports)

WHAT THIS DOES
    Checks what was typed into each form section before it is saved.
    Each check returns {field: problem}; empty means all good. The problem names
    match the "error" texts in strings.json, which say what to do about it.
READS
    The form's values, plus what other virtual switches already use.
WRITES
    Nothing. Returns problems.
"""

from .plug_sharing import OtherSwitch, find_switch_holding_a_shared_plug
from .season_dates import month_and_day
from .settings_keys import IN_SERVICE_FROM, IN_SERVICE_UNTIL, NAME, PLUGS, POWER_SENSORS

# Problem names. Each one has a message in strings.json under "error".
NAME_IS_EMPTY = "name_is_empty"
NAME_IS_TAKEN = "name_is_taken"
PLUG_IS_IN_SERVICE_ELSEWHERE = "plug_is_in_service_elsewhere"
SWITCH_WOULD_LOOP = "switch_would_loop"
PLUG_ALREADY_IN_GROUP = "plug_already_in_group"
"""These two are found by assign_choices.py, which needs every saved switch."""
NO_POWER_SENSOR_CHOSEN = "no_power_sensor_chosen"
SEASON_NEEDS_A_DATE = "season_needs_a_date"
SEASON_DATE_NOT_A_DAY = "season_date_not_a_day"


def check_basics(name: str, other_names: list[str]) -> dict[str, str]:
    """A name is needed, and no two virtual switches may share one (case doesn't matter)."""
    cleaned_name = name.strip()
    if not cleaned_name:
        return {NAME: NAME_IS_EMPTY}
    if cleaned_name.casefold() in {other.strip().casefold() for other in other_names}:
        return {NAME: NAME_IS_TAKEN}
    return {}


def check_shared_plugs(
    plugs: list[str], i_am_in_service: bool, others: list[OtherSwitch]
) -> dict[str, str]:
    """While this switch is in service, it can't take on a plug another in-service switch is using:
    the two would fight over it. Out of service, sharing is always fine."""
    if i_am_in_service and find_switch_holding_a_shared_plug(plugs, others):
        return {PLUGS: PLUG_IS_IN_SERVICE_ELSEWHERE}
    return {}


def check_power(track_running: bool, track_energy: bool, power_sensors: list[str] | None) -> dict[str, str]:
    """Running and energy use both come from power sensors, so either one needs at least one:
    chosen here, or from the virtual switches in it."""
    if (track_running or track_energy) and not power_sensors:
        return {POWER_SENSORS: NO_POWER_SENSOR_CHOSEN}
    return {}


def check_season(starts: str | None, ends: str | None) -> dict[str, str]:
    """In service by date: a first day, a last day, both or neither; each a real day ("12-01")."""
    for field, day in ((IN_SERVICE_FROM, starts), (IN_SERVICE_UNTIL, ends)):
        if day and month_and_day(day) is None:
            return {field: SEASON_DATE_NOT_A_DAY}
    return {}


def check_season_answer(by_date: bool, starts: str | None, ends: str | None) -> dict[str, str]:
    """The forms' "In service by date" turned on: at least one date, and each a real day."""
    if by_date and not starts and not ends:
        return {IN_SERVICE_FROM: SEASON_NEEDS_A_DATE}
    return check_season(starts, ends)
