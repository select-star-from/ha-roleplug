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
from .settings_keys import NAME, PLUGS, POWER_SENSOR

# Problem names. Each one has a message in strings.json under "error".
NAME_IS_EMPTY = "name_is_empty"
NAME_IS_TAKEN = "name_is_taken"
NO_PLUGS_CHOSEN = "no_plugs_chosen"
PLUG_IS_IN_SERVICE_ELSEWHERE = "plug_is_in_service_elsewhere"
NO_POWER_SENSOR_CHOSEN = "no_power_sensor_chosen"


def check_basics(name: str, other_names: list[str]) -> dict[str, str]:
    """A name is needed, and no two virtual switches may share one (case doesn't matter)."""
    cleaned_name = name.strip()
    if not cleaned_name:
        return {NAME: NAME_IS_EMPTY}
    if cleaned_name.casefold() in {other.strip().casefold() for other in other_names}:
        return {NAME: NAME_IS_TAKEN}
    return {}


def check_plugs(plugs: list[str]) -> dict[str, str]:
    """At least one plug. A plug may be shared with other virtual switches (see plug_sharing.py)."""
    if not plugs:
        return {PLUGS: NO_PLUGS_CHOSEN}
    return {}


def check_shared_plugs(
    plugs: list[str], i_am_in_service: bool, others: list[OtherSwitch]
) -> dict[str, str]:
    """While this switch is in service, it can't take on a plug another in-service switch is using:
    the two would fight over it. Out of service, sharing is always fine."""
    if i_am_in_service and find_switch_holding_a_shared_plug(plugs, others):
        return {PLUGS: PLUG_IS_IN_SERVICE_ELSEWHERE}
    return {}


def check_power(track_running: bool, track_energy: bool, power_sensor: str | None) -> dict[str, str]:
    """Running and energy use both come from a power sensor, so either one needs it chosen."""
    if (track_running or track_energy) and not power_sensor:
        return {POWER_SENSOR: NO_POWER_SENSOR_CHOSEN}
    return {}
