"""Saved settings from older RolePlug versions, brought up to date.  (pure: no Home Assistant imports)

WHAT THIS DOES
    Each upgrade takes one switch's saved settings and returns them in today's shape.
    __init__.py runs them once, when Home Assistant loads an older RolePlug entry,
    so an update arrives through the Marketplace with nothing to delete or set up again.
READS
    One switch's saved settings.
WRITES
    Nothing. Returns the upgraded settings.
"""

from typing import Any

from .settings_keys import (
    OLD_POWER_MONITORING,
    OLD_POWER_SENSOR,
    POWER_SENSORS,
    TRACK_ENERGY,
    TRACK_RUNNING,
)


def split_power_monitoring(settings: dict[str, Any]) -> dict[str, Any]:
    """"Power monitoring" used to turn on Running and Energy together. They're separate now;
    a switch that had it keeps both."""
    if OLD_POWER_MONITORING not in settings:
        return settings
    upgraded = {key: value for key, value in settings.items() if key != OLD_POWER_MONITORING}
    was_on = bool(settings[OLD_POWER_MONITORING])
    upgraded[TRACK_RUNNING] = was_on
    upgraded[TRACK_ENERGY] = was_on
    return upgraded


def list_power_sensors(settings: dict[str, Any]) -> dict[str, Any]:
    """There used to be one power sensor; now several can be added together. A switch that had
    one keeps it, as a list of one. A switch that had none has no list."""
    if OLD_POWER_SENSOR not in settings:
        return settings
    upgraded = {key: value for key, value in settings.items() if key != OLD_POWER_SENSOR}
    if settings[OLD_POWER_SENSOR]:
        upgraded[POWER_SENSORS] = [settings[OLD_POWER_SENSOR]]
    return upgraded


def upgrade_settings(settings: dict[str, Any]) -> dict[str, Any]:
    """Every upgrade, oldest first. Each leaves settings that are already up to date alone."""
    return list_power_sensors(split_power_monitoring(settings))
