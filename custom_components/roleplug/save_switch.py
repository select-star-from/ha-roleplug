"""Check and save a virtual switch's settings: the one way in, for the forms and the page alike.

WHAT THIS DOES
    problems_with: the checks a set of changes has to pass (setup_checks.py, and
    assign_choices.py for switches in switches), given what the other switches use.
    Only what's being changed is checked, and taking a plug or switch out always passes.
    save_changes: checks, then saves the changes to a switch and keeps every other
    setting. Moves the device too when its area changes.
    A new rule about saving belongs here, so the Edit setup form (edit_setup_form.py)
    and the switch's page (panel_api.py) can't end up doing different things.
READS
    The saved switches, which are in service, and the device's area.
WRITES
    The switch's sub-entry; __init__.py then restarts the switches. The device's area.
"""

from dataclasses import dataclass, field
from typing import Any

from homeassistant.config_entries import ConfigSubentry
from homeassistant.core import HomeAssistant

from .assign_choices import check_tree, only_existing
from .device import current_area_of_device, move_device_to_area
from .group_members import plugs_for_sharing
from .group_power import power_from_switches
from .other_virtual_switches import (
    names_of_other_switches,
    roleplug_entries,
    running_switch_of,
    summaries_of_other_switches,
)
from .settings_keys import (
    AREA,
    DEFAULT_SETTINGS,
    ICON,
    IN_SERVICE_FROM,
    IN_SERVICE_UNTIL,
    NAME,
    PLUGS,
    POWER_SENSORS,
    TRACK_ENERGY,
    TRACK_RUNNING,
    VIRTUAL_SWITCHES,
)
from .setup_checks import (
    check_basics,
    check_icon,
    check_power,
    check_season,
    check_shared_plugs,
)

ADDING_A_NEW_SWITCH = None
"""While adding there is no "this switch" yet, so every saved switch counts as "other"."""

CLEARABLE = (AREA, ICON, POWER_SENSORS, IN_SERVICE_FROM, IN_SERVICE_UNTIL)
"""Optional settings a change can remove, by giving None (or, for the power sensors, an empty list)."""


@dataclass(frozen=True)
class Problems:
    """Why something can't be saved. Counts as False when nothing is wrong."""

    by_field: dict[str, str] = field(default_factory=dict)
    """{field: problem}; each problem has a message in strings.json under "error"."""
    words: dict[str, str] = field(default_factory=dict)
    """What to fill in in the message, e.g. the other switch's name."""

    def __bool__(self) -> bool:
        return bool(self.by_field)


NO_PROBLEMS = Problems()


def settings_with(hass: HomeAssistant, changes: dict[str, Any], saved: ConfigSubentry | None) -> dict[str, Any]:
    """The whole settings once these changes are made. Cleared settings are left out, not saved empty."""
    settings = {**DEFAULT_SETTINGS, **(saved.data if saved else {}), **changes}
    for key in CLEARABLE:
        if not settings.get(key):
            settings.pop(key, None)
    if NAME in settings:
        settings[NAME] = settings[NAME].strip()
    if VIRTUAL_SWITCHES in settings:
        settings[VIRTUAL_SWITCHES] = only_existing(hass, settings[VIRTUAL_SWITCHES])
    return settings


def problems_with(hass: HomeAssistant, changes: dict[str, Any], saved: ConfigSubentry | None) -> Problems:
    """saved is None while adding a new switch."""
    switch_id = saved.subentry_id if saved else ADDING_A_NEW_SWITCH
    settings = settings_with(hass, changes, saved)
    plugs, virtual_switches = settings.get(PLUGS, []), settings.get(VIRTUAL_SWITCHES, [])
    before = saved.data if saved else {}
    plugs_added = set(plugs) - set(before.get(PLUGS, []))
    switches_added = set(virtual_switches) - set(before.get(VIRTUAL_SWITCHES, []))
    problems: dict[str, str] = {}
    words: dict[str, str] = {}
    if NAME in changes:
        problems |= check_basics(settings[NAME], names_of_other_switches(hass, switch_id))
    if ICON in changes:
        problems |= check_icon(settings.get(ICON))
    # What it has already may clash if a group was edited; that mustn't stop another change being saved,
    # least of all removing a plug, which can't make it worse.
    if saved and plugs_added:
        me = running_switch_of(hass, saved.subentry_id)
        problems |= check_shared_plugs(
            plugs_for_sharing(hass, plugs),
            bool(me and me.in_service),
            summaries_of_other_switches(hass, switch_id),
        )
    if plugs_added or switches_added:
        in_tree = check_tree(hass, switch_id, settings.get(NAME, ""), plugs, virtual_switches)
        if in_tree:
            problems[in_tree.field] = in_tree.problem
            words = in_tree.words
    if changes.keys() & {TRACK_RUNNING, TRACK_ENERGY, POWER_SENSORS}:
        sensors = settings.get(POWER_SENSORS) or power_from_switches(hass, switch_id, plugs, virtual_switches)["sensors"]
        # A group that tracks the power of the switches in it keeps its total while it's empty.
        had_none_of_its_own = (before.get(TRACK_RUNNING) or before.get(TRACK_ENERGY)) and not before.get(POWER_SENSORS)
        if not had_none_of_its_own:
            problems |= check_power(settings[TRACK_RUNNING], settings[TRACK_ENERGY], sensors)
    if changes.keys() & {IN_SERVICE_FROM, IN_SERVICE_UNTIL}:
        problems |= check_season(settings.get(IN_SERVICE_FROM), settings.get(IN_SERVICE_UNTIL))
    return Problems(problems, words)


def save_changes(hass: HomeAssistant, saved: ConfigSubentry, changes: dict[str, Any]) -> Problems:
    """Save these changes, unless there are problems with them; answers the problems.
    The name is also the title shown on RolePlug's page. Saving nothing new restarts nothing."""
    problems = problems_with(hass, changes, saved)
    if problems:
        return problems
    (roleplug,) = roleplug_entries(hass)
    settings = settings_with(hass, changes, saved)
    device_address = (roleplug.entry_id, saved.subentry_id)
    # Compared with where the device is now, not the saved area: the device page may have moved it.
    if AREA in changes and settings.get(AREA) != current_area_of_device(hass, *device_address):
        move_device_to_area(hass, *device_address, settings.get(AREA))
    title = settings.get(NAME, saved.title)
    hass.config_entries.async_update_subentry(roleplug, saved, title=title, data=settings)
    return NO_PROBLEMS
