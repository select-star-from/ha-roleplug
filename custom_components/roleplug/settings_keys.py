"""Names and defaults of every setting the setup forms save.

WHAT THIS DOES
    One place for the words the forms, the logic and the tests all share, so a
    setting is spelled the same everywhere.
READS / WRITES
    Nothing. Constants only.
"""

DOMAIN = "roleplug"
"""The integration's name inside Home Assistant."""
INTEGRATION_TITLE = "RolePlug"
"""The one RolePlug entry's title on the Devices & services page."""
VIRTUAL_SWITCH = "virtual_switch"
"""The kind of sub-entry each virtual switch is saved as, under the one RolePlug entry."""

# ── Basics ────────────────────────────────────────────────────────────────
NAME = "name"
SHOW_AS = "show_as"
SHOW_AS_SWITCH = "switch"
SHOW_AS_LIGHT = "light"
SHOW_AS_CHOICES = [SHOW_AS_SWITCH, SHOW_AS_LIGHT]
AREA = "area"
ICON = "icon"
"""Optional. Left empty, Home Assistant's standard switch or light icon is used."""

# ── Plugs ─────────────────────────────────────────────────────────────────
PLUGS = "plugs"
VIRTUAL_SWITCHES = "virtual_switches"
"""Ids of other virtual switches assigned to this one, beside or instead of plugs. Missing means none."""
SHOWS_ON_WHEN = "shows_on_when"
SHOWS_ON_WHEN_ANY_PLUG_IS_ON = "any"
SHOWS_ON_WHEN_ALL_PLUGS_ARE_ON = "all"
SHOWS_ON_WHEN_CHOICES = [SHOWS_ON_WHEN_ANY_PLUG_IS_ON, SHOWS_ON_WHEN_ALL_PLUGS_ARE_ON]
DEFAULT_SHOWS_ON_WHEN = SHOWS_ON_WHEN_ANY_PLUG_IS_ON
"""Any: suits a string of decorations, where one lit plug means "the lights are on"."""

SWITCHABLE_PLUG_DOMAINS = ["switch", "light", "fan", "input_boolean"]
"""Kinds of entity that can sit behind a virtual switch: all turn on and off the same way."""

# ── Power: running and energy use ─────────────────────────────────────────
POWER_SENSORS = "power_sensors"
"""Where both readings come from: the plugs' own power sensors, in watts, added together."""
OLD_POWER_SENSOR = "power_sensor"
"""Before several could be added together, there was one. settings_upgrades.py converts it."""
TRACK_RUNNING = "track_running"
"""Show when it's running: actually working, not just switched on. Adds Running and Power."""
TRACK_ENERGY = "track_energy"
"""Track energy use: a running total for the Energy dashboard. Adds Power and Energy."""
OLD_POWER_MONITORING = "power_monitoring"
"""Before the split, one choice turned both on. settings_upgrades.py converts it."""
RUNNING_ABOVE_WATTS = "running_above_watts"
RUNNING_FOR_SECONDS = "running_for_seconds"
STOPPED_FOR_SECONDS = "stopped_for_seconds"

DEFAULT_RUNNING_ABOVE_WATTS = 20
"""Above the standby draw of a typical appliance (a few watts) and well below its running draw."""
DEFAULT_RUNNING_FOR_SECONDS = 5
"""Long enough that a start-up spike doesn't count as running."""
DEFAULT_STOPPED_FOR_SECONDS = 0
"""Off at the first low reading, as it was before this setting existed: an update changes nobody's automations."""

LOWEST_RUNNING_ABOVE_WATTS = 0
HIGHEST_RUNNING_ABOVE_WATTS = 5000
"""A 230 V / 20 A circuit tops out below this; anything higher is a typing mistake."""
LOWEST_RUNNING_FOR_SECONDS = 0
HIGHEST_RUNNING_FOR_SECONDS = 3600
"""An hour. Longer than that is not "ignore brief spikes" any more."""
LOWEST_STOPPED_FOR_SECONDS = 0
HIGHEST_STOPPED_FOR_SECONDS = 3600
"""An hour. "Tell me when it's finished" would come too late to be of use."""

# ── Schedule switch ───────────────────────────────────────────────────────
SCHEDULE_SWITCH = "schedule_switch"

# ── Offline plugs ─────────────────────────────────────────────────────────
WARN_OFFLINE_AFTER = "warn_offline_after"
NEVER = "never"
WARN_OFFLINE_CHOICES = ["1", "2", "8", "24", NEVER]
"""Hours, as text: that's what Home Assistant's forms can offer."""
DEFAULT_WARN_OFFLINE_AFTER = "24"
"""Long enough for a router update, a power cut, or borrowing the plug for an afternoon."""

# ── In service by date ────────────────────────────────────────────────────
IN_SERVICE_FROM = "in_service_from"
IN_SERVICE_UNTIL = "in_service_until"
"""Optional, both or neither: "MM-DD", every year (season_dates.py). Missing means In service
is only changed by hand or by the Put in service action."""
IN_SERVICE_BY_DATE = "in_service_by_date"
"""The Reconfigure form's on/off for the two dates. Not saved: the dates being there is the answer."""

# ── Defaults for a brand-new switch ───────────────────────────────────────
DEFAULT_SETTINGS = {
    SHOWS_ON_WHEN: DEFAULT_SHOWS_ON_WHEN,
    TRACK_RUNNING: False,
    TRACK_ENERGY: False,
    RUNNING_ABOVE_WATTS: DEFAULT_RUNNING_ABOVE_WATTS,
    RUNNING_FOR_SECONDS: DEFAULT_RUNNING_FOR_SECONDS,
    STOPPED_FOR_SECONDS: DEFAULT_STOPPED_FOR_SECONDS,
    SCHEDULE_SWITCH: False,
    WARN_OFFLINE_AFTER: DEFAULT_WARN_OFFLINE_AFTER,
}
