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

from .settings_keys import NAME, PLUGS, POWER_SENSOR

# Problem names. Each one has a message in strings.json under "error".
NAME_IS_EMPTY = "name_is_empty"
NAME_IS_TAKEN = "name_is_taken"
NO_PLUGS_CHOSEN = "no_plugs_chosen"
PLUG_IS_USED_ELSEWHERE = "plug_is_used_elsewhere"
NO_POWER_SENSOR_CHOSEN = "no_power_sensor_chosen"


def check_basics(name: str, other_names: list[str]) -> dict[str, str]:
    """A name is needed, and no two virtual switches may share one (case doesn't matter)."""
    cleaned_name = name.strip()
    if not cleaned_name:
        return {NAME: NAME_IS_EMPTY}
    if cleaned_name.casefold() in {other.strip().casefold() for other in other_names}:
        return {NAME: NAME_IS_TAKEN}
    return {}


def find_plug_used_elsewhere(
    plugs: list[str], plugs_used_elsewhere: dict[str, str]
) -> tuple[str, str] | None:
    """The first chosen plug that another switch already uses, with that switch's name."""
    for plug in plugs:
        if plug in plugs_used_elsewhere:
            return plug, plugs_used_elsewhere[plug]
    return None


def check_plugs(plugs: list[str], plugs_used_elsewhere: dict[str, str]) -> dict[str, str]:
    """At least one plug, and none that another virtual switch already controls.

    One plug in two switches would make them fight: turning one off turns the
    other's plug off too.
    """
    if not plugs:
        return {PLUGS: NO_PLUGS_CHOSEN}
    if find_plug_used_elsewhere(plugs, plugs_used_elsewhere):
        return {PLUGS: PLUG_IS_USED_ELSEWHERE}
    return {}


def check_power_monitoring(power_monitoring: bool, power_sensor: str | None) -> dict[str, str]:
    """With power monitoring on, a power sensor must be chosen."""
    if power_monitoring and not power_sensor:
        return {POWER_SENSOR: NO_POWER_SENSOR_CHOSEN}
    return {}
