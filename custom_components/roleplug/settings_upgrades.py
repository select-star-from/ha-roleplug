"""Saved settings from older RolePlug versions, brought up to date.  (pure: no Home Assistant imports)

WHAT THIS DOES
    Each upgrade takes one switch's saved settings and returns them in today's shape.
    __init__.py runs them once, when Home Assistant loads an older RolePlug entry,
    so an update arrives through HACS with nothing to delete or set up again.
READS
    One switch's saved settings.
WRITES
    Nothing. Returns the upgraded settings.
"""

from .settings_keys import OLD_POWER_MONITORING, TRACK_ENERGY, TRACK_RUNNING


def split_power_monitoring(settings: dict) -> dict:
    """"Power monitoring" used to turn on Running and Energy together. They're separate now;
    a switch that had it keeps both."""
    if OLD_POWER_MONITORING not in settings:
        return settings
    upgraded = {key: value for key, value in settings.items() if key != OLD_POWER_MONITORING}
    was_on = bool(settings[OLD_POWER_MONITORING])
    upgraded[TRACK_RUNNING] = was_on
    upgraded[TRACK_ENERGY] = was_on
    return upgraded
