"""Which entities one virtual switch's device holds.  (pure: no Home Assistant imports)

WHAT THIS DOES
    From the saved settings, lists the entities the device should have. The
    entity files use it to decide what to create, and __init__.py uses it to
    remove entities a setting change made unnecessary (e.g. energy tracking off).
READS
    The switch's settings.
WRITES
    Nothing.
"""

from collections.abc import Mapping
from typing import Any

from .season_energy import has_seasons
from .settings_keys import (
    IN_SERVICE_FROM,
    PLUGS,
    SCHEDULE_SWITCH,
    SHOW_AS,
    SHOW_AS_LIGHT,
    TRACK_ENERGY,
    TRACK_RUNNING,
    VIRTUAL_SWITCHES,
)

# Each entity's key. Its unique id is "<switch id>_<key>".
THE_SWITCH = "the_switch"
IN_SERVICE = "in_service"
AUTOMATIC_SCHEDULE = "automatic_schedule"
RUNNING = "running"
POWER = "power"
ENERGY = "energy"
ENERGY_THIS_SEASON = "energy_this_season"
PARTLY_ON = "partly_on"
PLUG_OFFLINE = "plug_offline"

ENTITY_PLATFORM_OF = {
    IN_SERVICE: "switch",
    AUTOMATIC_SCHEDULE: "switch",
    RUNNING: "binary_sensor",
    POWER: "sensor",
    ENERGY: "sensor",
    ENERGY_THIS_SEASON: "sensor",
    PARTLY_ON: "binary_sensor",
    PLUG_OFFLINE: "binary_sensor",
}
"""The Home Assistant platform (entity file) that creates each entity. The switch itself depends on "show as"."""


def platform_of_the_switch(settings: Mapping[str, Any]) -> str:
    """The switch itself is a light or a switch, as chosen in Basics."""
    return "light" if settings.get(SHOW_AS) == SHOW_AS_LIGHT else "switch"


ONE_PLUG = 1


def entities_this_switch_needs(settings: Mapping[str, Any], has_group: bool = False) -> dict[str, str]:
    """{entity key: platform} for every entity the device should hold right now.
    has_group: one of its plugs is a Home Assistant group, so there may be several plugs behind it."""
    needed = {
        THE_SWITCH: platform_of_the_switch(settings),
        IN_SERVICE: ENTITY_PLATFORM_OF[IN_SERVICE],
    }
    if settings.get(PLUGS) or settings.get(VIRTUAL_SWITCHES):
        needed[PLUG_OFFLINE] = ENTITY_PLATFORM_OF[PLUG_OFFLINE]
    if has_group or settings.get(VIRTUAL_SWITCHES) or len(settings.get(PLUGS) or []) > ONE_PLUG:
        needed[PARTLY_ON] = ENTITY_PLATFORM_OF[PARTLY_ON]
    if settings.get(SCHEDULE_SWITCH):
        needed[AUTOMATIC_SCHEDULE] = ENTITY_PLATFORM_OF[AUTOMATIC_SCHEDULE]
    if settings.get(TRACK_RUNNING):
        needed[RUNNING] = ENTITY_PLATFORM_OF[RUNNING]
    if settings.get(TRACK_ENERGY):
        needed[ENERGY] = ENTITY_PLATFORM_OF[ENERGY]
        if has_seasons(settings.get(IN_SERVICE_FROM)):
            needed[ENERGY_THIS_SEASON] = ENTITY_PLATFORM_OF[ENERGY_THIS_SEASON]
    if settings.get(TRACK_RUNNING) or settings.get(TRACK_ENERGY):
        needed[POWER] = ENTITY_PLATFORM_OF[POWER]
    return needed


def unique_id_for(switch_id: str, entity_key: str) -> str:
    """The id Home Assistant uses to recognise an entity across restarts and renames."""
    return f"{switch_id}_{entity_key}"
