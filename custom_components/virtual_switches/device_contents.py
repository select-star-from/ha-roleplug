"""Which entities one virtual switch's device holds.  (pure: no Home Assistant imports)

WHAT THIS DOES
    From the saved settings, lists the entities the device should have. The
    entity files use it to decide what to create, and __init__.py uses it to
    remove entities a setting change made unnecessary (e.g. power monitoring off).
READS
    The switch's settings.
WRITES
    Nothing.
"""

from .settings_keys import POWER_MONITORING, SCHEDULE_SWITCH, SHOW_AS, SHOW_AS_LIGHT

# Each entity's key. Its unique id is "<config entry id>_<key>".
THE_SWITCH = "the_switch"
IN_USE_THIS_SEASON = "in_use_this_season"
AUTOMATIC_SCHEDULE = "automatic_schedule"
RUNNING = "running"
POWER = "power"
ENERGY = "energy"

ENTITY_PLATFORM_OF = {
    IN_USE_THIS_SEASON: "switch",
    AUTOMATIC_SCHEDULE: "switch",
    RUNNING: "binary_sensor",
    POWER: "sensor",
    ENERGY: "sensor",
}
"""The Home Assistant platform (entity file) that creates each entity. The switch itself depends on "show as"."""


def platform_of_the_switch(settings: dict) -> str:
    """The switch itself is a light or a switch, as chosen in Basics."""
    return "light" if settings.get(SHOW_AS) == SHOW_AS_LIGHT else "switch"


def entities_this_switch_needs(settings: dict) -> dict[str, str]:
    """{entity key: platform} for every entity the device should hold right now."""
    needed = {
        THE_SWITCH: platform_of_the_switch(settings),
        IN_USE_THIS_SEASON: ENTITY_PLATFORM_OF[IN_USE_THIS_SEASON],
    }
    if settings.get(SCHEDULE_SWITCH):
        needed[AUTOMATIC_SCHEDULE] = ENTITY_PLATFORM_OF[AUTOMATIC_SCHEDULE]
    if settings.get(POWER_MONITORING):
        for key in (RUNNING, POWER, ENERGY):
            needed[key] = ENTITY_PLATFORM_OF[key]
    return needed


def unique_id_for(config_entry_id: str, entity_key: str) -> str:
    """The id Home Assistant uses to recognise an entity across restarts and renames."""
    return f"{config_entry_id}_{entity_key}"
