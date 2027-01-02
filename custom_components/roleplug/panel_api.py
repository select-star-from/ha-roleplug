"""What the RolePlug page in the sidebar can ask Home Assistant for.

WHAT THIS DOES
    "roleplug/switches": every virtual switch, with what the page shows about it
        (name, entity ids, switch or light, area, plugs, icon, device). The page reads
        live on/off state itself, straight from Home Assistant, so it never goes stale.
    "roleplug/switch": one switch's page: its entities, settings, plugs and who shares
        them, every switch in it, the automations and scripts that use it, and whether
        Node-RED is set up.
    "roleplug/add_choices": what the guided Add can offer: plugs, areas, names taken.
    "roleplug/assign_choices": which virtual switches and plugs can be assigned, given the
        answers so far, and why not (assign_choices.py).
    "roleplug/dates_change": what new dates would do to Energy this season, to say so before
        saving (season_energy.py).
    "roleplug/plug_power_sensors": the power sensors that belong to the chosen plugs, and
        those of the chosen virtual switches.
    "roleplug/suggest_running": when it counts as running, going by the past readings of the
        chosen power sensors (power_history.py), or why there's no suggestion; and those
        readings, for a graph.
    "roleplug/add_switch": save a new virtual switch, after the same checks the forms use.
    "roleplug/delete_switch": delete a virtual switch and everything it made.
    "roleplug/texts": the explanations, word for word as Home Assistant's own forms show
        them (strings.json), so the page never repeats them in its own words.
    "roleplug/update_switch": save changes made on a switch's page, as the Edit setup form
        does (save_switch.py).
        Show as can't change: it decides the entity id.
    "roleplug/entity_id_changes": a switch's entity ids, the one that matches its name, and
        the automations and scripts that use them (matching_entity_ids.py).
    "roleplug/change_entity_ids": change them all to the chosen one and its endings.
    "roleplug/plugs": the Plugs tab: every plug from its own side (plug_overview.py), and
        whether Node-RED is set up.
    "roleplug/energy_counted_twice": what the Energy dashboard counts twice, and what to do
        about it (energy_dashboard.py). On its own, so that the pages still work without it.
    "roleplug/set_assignable": whether a plug is offered when choosing plugs (plug_choices.py).
    "roleplug/move_automation", "roleplug/add_schedule_check": an automation's settings, changed to use a virtual
        switch instead of its plugs (move_automations.py), or to check its Automatic schedule
        (schedule_check.py). The page saves them, through Home Assistant's own editor.
    "roleplug/moved_automations", "roleplug/remember_move", "roleplug/forget_move": what RolePlug changed,
        for Undo (moved_automations.py).
    Admins only, like the page itself.
READS
    The saved switches, the entity, device and area registries, the plugs' states, the power
    sensors' history.
WRITES
    A new, changed or deleted virtual switch (a sub-entry of RolePlug); __init__.py
    then starts, restarts or removes it. A switch's entity ids. Which plugs are assignable.
"""

from dataclasses import asdict
from types import MappingProxyType
from typing import Any

import probatio as vol
from homeassistant.components import websocket_api
from homeassistant.config_entries import ConfigSubentry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import area_registry, device_registry, entity_registry
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.device_registry import DeviceEntry
from homeassistant.util import dt as dt_util

from .assign_choices import assign_choices, describe_chains_above, only_existing
from .device_contents import (
    AUTOMATIC_SCHEDULE,
    ENERGY,
    ENERGY_THIS_SEASON,
    ENTITY_PLATFORM_OF,
    IN_SERVICE,
    PARTLY_ON,
    POWER,
    RUNNING,
    THE_SWITCH,
    platform_of_the_switch,
)
from .energy_dashboard import energy_counted_twice
from .group_members import is_group, plugs_for_sharing, virtual_switch_behind
from .group_power import power_from_switches
from .matching_entity_ids import (
    change_entity_ids,
    endings_of,
    suggested_id,
    wait_until_restarted,
)
from .move_automations import point_at_switch, settings_passed_on
from .moved_automations import moved_automations
from .node_red import node_red_is_set_up
from .other_virtual_switches import (
    entity_id_of,
    entity_ids_of_switches,
    name_of,
    names_of_other_switches,
    roleplug_entries,
    running_switch_of,
    saved_switches,
    summaries_of_other_switches,
)
from .plug_choices import name_of_plug, plug_choices, plugs_on_offer
from .plug_overview import describe_every_plug
from .plug_power_sensors import (
    chosen_sensors_added_up_twice,
    power_sensors_of_plugs,
)
from .plug_sharing import (
    OtherSwitch,
    switches_sharing_plugs,
    switches_to_take_out_of_service,
)
from .power_history import (
    LONGEST_PERIOD_DAYS,
    SHORTEST_PERIOD_DAYS,
    USUAL_PERIOD_DAYS,
    power_so_far,
)
from .real_plugs import every_plug, leads_back_to
from .save_switch import (
    ADDING_A_NEW_SWITCH,
    CLEARABLE,
    Problems,
    problems_with,
    save_changes,
    settings_with,
)
from .schedule_check import add_check
from .season_dates import month_and_day
from .settings_keys import (
    AREA,
    DEFAULT_SETTINGS,
    DOMAIN,
    HIGHEST_RUNNING_ABOVE_WATTS,
    HIGHEST_RUNNING_FOR_SECONDS,
    HIGHEST_STOPPED_FOR_SECONDS,
    ICON,
    IN_SERVICE_FROM,
    IN_SERVICE_UNTIL,
    LOWEST_RUNNING_ABOVE_WATTS,
    LOWEST_RUNNING_FOR_SECONDS,
    LOWEST_STOPPED_FOR_SECONDS,
    NAME,
    PLUGS,
    POWER_SENSORS,
    RUNNING_ABOVE_WATTS,
    RUNNING_FOR_SECONDS,
    SCHEDULE_SWITCH,
    SHOW_AS,
    SHOW_AS_CHOICES,
    SHOW_AS_SWITCH,
    SHOWS_ON_WHEN,
    SHOWS_ON_WHEN_CHOICES,
    STOPPED_FOR_SECONDS,
    TRACK_ENERGY,
    TRACK_RUNNING,
    VIRTUAL_SWITCH,
    VIRTUAL_SWITCHES,
    WARN_OFFLINE_AFTER,
    WARN_OFFLINE_CHOICES,
)
from .setup_checks import PLUG_IS_IN_SERVICE_ELSEWHERE
from .shared_texts import shared_texts
from .switch_usage import (
    AUTOMATION,
    SCRIPT,
    automations_and_scripts_using,
    checking_and_ignoring,
    with_registry_id,
)

NAMED_WITH_A_PHRASE = (AUTOMATION, SCRIPT, "scene")

LIST_SWITCHES = f"{DOMAIN}/switches"
SWITCH_DETAILS = f"{DOMAIN}/switch"
ADD_CHOICES = f"{DOMAIN}/add_choices"
ASSIGN_CHOICES = f"{DOMAIN}/assign_choices"
DATES_CHANGE = f"{DOMAIN}/dates_change"
PLUG_POWER_SENSORS = f"{DOMAIN}/plug_power_sensors"
SUGGEST_RUNNING = f"{DOMAIN}/suggest_running"
ADD_SWITCH = f"{DOMAIN}/add_switch"
UPDATE_SWITCH = f"{DOMAIN}/update_switch"
ENTITY_ID_CHANGES = f"{DOMAIN}/entity_id_changes"
CHANGE_ENTITY_IDS = f"{DOMAIN}/change_entity_ids"
DELETE_SWITCH = f"{DOMAIN}/delete_switch"
TEXTS = f"{DOMAIN}/texts"
LIST_PLUGS = f"{DOMAIN}/plugs"
ENERGY_COUNTED_TWICE = f"{DOMAIN}/energy_counted_twice"
SET_ASSIGNABLE = f"{DOMAIN}/set_assignable"
MOVE_AUTOMATION = f"{DOMAIN}/move_automation"
ADD_SCHEDULE_CHECK = f"{DOMAIN}/add_schedule_check"
MOVED_AUTOMATIONS = f"{DOMAIN}/moved_automations"
REMEMBER_MOVE = f"{DOMAIN}/remember_move"
FORGET_MOVE = f"{DOMAIN}/forget_move"
AUTOMATION_OR_SCRIPT = vol.In((AUTOMATION, SCRIPT))

NEW_SWITCH_SETTINGS = vol.Schema(
    {
        vol.Required(NAME): cv.string,
        vol.Required(SHOW_AS): vol.In(SHOW_AS_CHOICES),
        vol.Optional(AREA): cv.string,
        vol.Optional(ICON): cv.string,  # save_switch.py checks it, and says what to do
        vol.Optional(PLUGS, default=list): [cv.entity_id],
        vol.Optional(VIRTUAL_SWITCHES): [str],
        vol.Required(SHOWS_ON_WHEN): vol.In(SHOWS_ON_WHEN_CHOICES),
        vol.Optional(POWER_SENSORS): [cv.entity_id],
        vol.Required(TRACK_RUNNING): cv.boolean,
        vol.Required(TRACK_ENERGY): cv.boolean,
        vol.Optional(RUNNING_ABOVE_WATTS): vol.All(
            vol.Coerce(float), vol.Range(LOWEST_RUNNING_ABOVE_WATTS, HIGHEST_RUNNING_ABOVE_WATTS)
        ),
        vol.Optional(RUNNING_FOR_SECONDS): vol.All(
            vol.Coerce(float), vol.Range(LOWEST_RUNNING_FOR_SECONDS, HIGHEST_RUNNING_FOR_SECONDS)
        ),
        vol.Optional(STOPPED_FOR_SECONDS): vol.All(
            vol.Coerce(float), vol.Range(LOWEST_STOPPED_FOR_SECONDS, HIGHEST_STOPPED_FOR_SECONDS)
        ),
        vol.Required(SCHEDULE_SWITCH): cv.boolean,
        vol.Optional(WARN_OFFLINE_AFTER): vol.In(WARN_OFFLINE_CHOICES),
        vol.Optional(IN_SERVICE_FROM): cv.string,
        vol.Optional(IN_SERVICE_UNTIL): cv.string,
    }
)
"""Everything the guided Add sends: the same settings the Add form saves."""


def changeable(key: str, check: Any) -> tuple[vol.Optional, Any]:
    """One setting a change may send: always optional, and None clears the clearable ones."""
    return vol.Optional(key), vol.Any(None, check) if key in CLEARABLE else check


CHANGED_SETTINGS = vol.Schema(
    dict(
        changeable(field.schema, check)
        for field, check in NEW_SWITCH_SETTINGS.schema.items()
        if field.schema != SHOW_AS
    )
)
"""What a switch's page may send: any of the Add's settings except Show as."""


def register_panel_api(hass: HomeAssistant) -> None:
    """Make the page's commands available. Done once, when the integration loads."""
    for command in (
        list_switches, switch_details, add_choices, assign_choices_now, dates_change, counted_twice_now, plug_power_sensors, suggest_when_running, add_switch, update_switch, delete_switch, texts,
        list_plugs, set_assignable, move_automation, add_schedule_check, list_moved, remember_move, forget_move, entity_id_changes, change_the_entity_ids,
    ):
        websocket_api.async_register_command(hass, command)


@websocket_api.websocket_command({"type": LIST_SWITCHES})
@websocket_api.require_admin
@callback
def list_switches(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, message: dict[str, Any]
) -> None:
    connection.send_result(message["id"], {"switches": describe_every_switch(hass)})


def describe_every_switch(hass: HomeAssistant) -> list[dict[str, Any]]:
    return [describe_switch(hass, saved) for saved in saved_switches(hass)]


def device_of(hass: HomeAssistant, switch_id: str) -> DeviceEntry | None:
    devices = device_registry.async_get(hass)
    for entry in roleplug_entries(hass):
        device = devices.async_get_device_by_identifier((DOMAIN, switch_id), entry.entry_id)
        if device:
            return device
    return None


def area_id_of(hass: HomeAssistant, saved: ConfigSubentry) -> str | None:
    """Where the device is now: it may have been moved on the device page since the area was chosen."""
    device = device_of(hass, saved.subentry_id)
    return device.area_id if device else saved.data.get(AREA)


def describe_switch(hass: HomeAssistant, saved: ConfigSubentry) -> dict[str, Any]:
    """What the list shows about one switch."""
    settings = {**DEFAULT_SETTINGS, **saved.data}
    device = device_of(hass, saved.subentry_id)
    area_id = area_id_of(hass, saved)
    area = area_registry.async_get(hass).async_get_area(area_id) if area_id else None
    return {
        "id": saved.subentry_id,
        "name": name_of(saved),
        "entity_id": entity_id_of(hass, saved.subentry_id, THE_SWITCH, platform_of_the_switch(settings)),
        "in_service_entity_id": entity_id_of(hass, saved.subentry_id, IN_SERVICE, SHOW_AS_SWITCH),
        "show_as": settings.get(SHOW_AS, SHOW_AS_SWITCH),
        "plugs": list(settings.get(PLUGS, [])),
        "in_service_entity_ids_inside": [each["in_service_entity_id"] for each in describe_switches_in(hass, saved.subentry_id)],
        "switch_count": len(only_existing(hass, settings.get(VIRTUAL_SWITCHES, []))),
        "area": area.name if area else None,
        "icon": settings.get(ICON),
        "device_id": device.id if device else None,
        "track_running": bool(settings[TRACK_RUNNING]),
        "track_energy": bool(settings[TRACK_ENERGY]),
    }


def describe_switches_in(hass: HomeAssistant, switch_id: str) -> list[dict[str, Any]]:
    """Every switch in it, at any depth: those that go in and out of service and pause with it."""
    running = running_switch_of(hass, switch_id)
    return [
        {
            "id": inside.switch_id,
            "name": inside.name,
            "in_service_entity_id": entity_id_of(hass, inside.switch_id, IN_SERVICE, SHOW_AS_SWITCH),
        }
        for inside in (running.switches_in_it if running else [])
    ]


# ── One switch's page ─────────────────────────────────────────────────────
@websocket_api.websocket_command({vol.Required("type"): SWITCH_DETAILS, vol.Required("switch_id"): str})
@websocket_api.require_admin
@callback
def switch_details(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, message: dict[str, Any]
) -> None:
    saved = next((s for s in saved_switches(hass) if s.subentry_id == message["switch_id"]), None)
    if saved is None:
        connection.send_error(message["id"], websocket_api.ERR_NOT_FOUND, "That virtual switch no longer exists.")
        return
    connection.send_result(message["id"], describe_one_switch_fully(hass, saved))


def describe_one_switch_fully(hass: HomeAssistant, saved: ConfigSubentry) -> dict[str, Any]:
    switch_id = saved.subentry_id
    settings = {**DEFAULT_SETTINGS, **saved.data}
    described = describe_switch(hass, saved)
    entities = {
        key: entity_id_of(hass, switch_id, key, ENTITY_PLATFORM_OF[key])
        for key in (AUTOMATIC_SCHEDULE, RUNNING, POWER, ENERGY, ENERGY_THIS_SEASON, PARTLY_ON)
    }
    registry = entity_registry.async_get(hass)
    others = summaries_of_other_switches(hass, switch_id)

    def describe_sharers(shared_plugs: list[str], those: list[OtherSwitch]) -> list[dict[str, Any]]:
        return [
            {
                "id": other.switch_id,
                "name": other.name,
                "in_service_entity_id": entity_id_of(hass, other.switch_id, IN_SERVICE, SHOW_AS_SWITCH),
                "inside": describe_switches_in(hass, other.switch_id),
            }
            for other in switches_sharing_plugs(shared_plugs, those)
        ]

    def describe_with_sharers(inside: dict[str, Any]) -> dict[str, Any]:
        """Its Automatic schedule, and who might keep it out of service."""
        running = running_switch_of(hass, inside["id"])
        return {
            **inside,
            "schedule_entity_id": entity_id_of(hass, inside["id"], AUTOMATIC_SCHEDULE, ENTITY_PLATFORM_OF[AUTOMATIC_SCHEDULE]),
            "shared_with": describe_sharers(
                running.plugs_for_sharing if running else [], summaries_of_other_switches(hass, inside["id"])
            ),
        }

    plugs = [
        {
            "entity_id": plug,
            "device_id": registered.device_id if (registered := registry.async_get(plug)) else None,
            "is_group": is_group(hass, plug),
            "loops_back": leads_back_to(hass, switch_id, plug),
            "shared_with": describe_sharers(plugs_for_sharing(hass, [plug]), others),
        }
        for plug in described["plugs"]
    ]
    assigned = [*described["plugs"], *entity_ids_of_switches(hass, settings.get(VIRTUAL_SWITCHES, []))]
    described_switches = {each["id"]: each for each in describe_every_switch(hass)}
    schedule = entities[AUTOMATIC_SCHEDULE]
    checking, ignoring = (
        checking_and_ignoring(hass, described["entity_id"], schedule) if schedule and described["entity_id"] else ([], [])
    )
    return {
        **described,
        "entities": entities,
        "settings": {
            **{
                key: settings.get(key)
                for key in (
                    SHOWS_ON_WHEN, POWER_SENSORS, RUNNING_ABOVE_WATTS, RUNNING_FOR_SECONDS, STOPPED_FOR_SECONDS,
                    SCHEDULE_SWITCH, IN_SERVICE_FROM, IN_SERVICE_UNTIL, WARN_OFFLINE_AFTER,
                )
            },
            # The page sends this back with every change, so it has to be where the device is now.
            AREA: area_id_of(hass, saved),
        },
        "plugs": plugs,
        "virtual_switches": [
            described_switches[inside]
            for inside in only_existing(hass, settings.get(VIRTUAL_SWITCHES, []))
        ],
        "switches_inside": [describe_with_sharers(each) for each in describe_switches_in(hass, switch_id)],
        "every_plug": describe_plugs_inside(hass, assigned),
        "power_from_switches": power_from_switches(
            hass, switch_id, settings.get(PLUGS, []), settings.get(VIRTUAL_SWITCHES, [])
        ),
        "power_added_up_twice": chosen_sensors_added_up_twice(hass, settings.get(POWER_SENSORS) or []),
        "groups_above": describe_chains_above(hass, switch_id),
        "used_by": automations_and_scripts_using(hass, described["entity_id"]) if described["entity_id"] else [],
        "schedule_used_by": automations_and_scripts_using(hass, schedule) if schedule else [],
        "schedule_checked_by": checking,
        "schedule_ignored_by": ignoring,
        "node_red": node_red_is_set_up(hass),
    }


def describe_plugs_inside(hass: HomeAssistant, assigned: list[str]) -> list[dict[str, Any]]:
    """Every real plug at any depth, once, and by name what it's reached through."""
    registry = entity_registry.async_get(hass)
    names = {saved.subentry_id: name_of(saved) for saved in saved_switches(hass)}

    def shown_name(entity_id: str) -> str:
        switch_id = virtual_switch_behind(hass, entity_id)
        state = hass.states.get(entity_id)
        return (names.get(switch_id) if switch_id else None) or (state.name if state else entity_id)

    return [
        {
            "entity_id": plug.entity_id,
            "device_id": registered.device_id if (registered := registry.async_get(plug.entity_id)) else None,
            "through": [shown_name(each) for each in plug.through],
            "in_service": plug.in_service,
        }
        for plug in every_plug(hass, assigned)
    ]


# ── The guided Add ────────────────────────────────────────────────────────
@websocket_api.websocket_command({vol.Required("type"): ADD_CHOICES, vol.Optional("switch_id"): str})
@websocket_api.require_admin
@callback
def add_choices(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, message: dict[str, Any]
) -> None:
    """switch_id: when changing a switch, whose plugs stay on offer even if unassignable."""
    changing = next((s for s in saved_switches(hass) if s.subentry_id == message.get("switch_id")), None)
    connection.send_result(
        message["id"],
        {
            "plugs": plugs_on_offer(hass, keep=list(changing.data.get(PLUGS, [])) if changing else []),
            "areas": [
                {"area_id": area.id, "name": area.name}
                for area in area_registry.async_get(hass).async_list_areas()
            ],
            "names_taken": names_of_other_switches(hass, ADDING_A_NEW_SWITCH),
        },
    )


@websocket_api.websocket_command(
    {
        vol.Required("type"): ASSIGN_CHOICES,
        vol.Optional("switch_id"): str,
        vol.Required(PLUGS): [cv.entity_id],
        vol.Required(VIRTUAL_SWITCHES): [str],
    }
)
@websocket_api.require_admin
@callback
def assign_choices_now(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, message: dict[str, Any]
) -> None:
    virtual_switches = only_existing(hass, message[VIRTUAL_SWITCHES])
    connection.send_result(message["id"], assign_choices(hass, message.get("switch_id"), message[PLUGS], virtual_switches))


def day_of_the_year(value: Any) -> str:
    if not isinstance(value, str) or month_and_day(value) is None:
        raise vol.Invalid("not a day of the year")
    return value


@websocket_api.websocket_command(
    {
        vol.Required("type"): DATES_CHANGE,
        vol.Required("switch_id"): str,
        vol.Required(IN_SERVICE_FROM): vol.Any(None, day_of_the_year),
        vol.Required(IN_SERVICE_UNTIL): vol.Any(None, day_of_the_year),
    }
)
@websocket_api.require_admin
@callback
def dates_change(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, message: dict[str, Any]
) -> None:
    """None: nothing has been counted yet, so there's nothing to say."""
    running = running_switch_of(hass, message["switch_id"])
    happens = None
    if running is not None and running.season_energy.kilowatt_hours is not None:
        happens = running.season_energy.what_happens(
            dt_util.now().date(), message[IN_SERVICE_FROM], message[IN_SERVICE_UNTIL]
        )
    connection.send_result(message["id"], {"energy_this_season": happens})


@websocket_api.websocket_command(
    {
        vol.Required("type"): PLUG_POWER_SENSORS,
        vol.Optional("switch_id"): str,
        vol.Required(PLUGS): [cv.entity_id],
        vol.Optional(VIRTUAL_SWITCHES, default=[]): [str],
    }
)
@websocket_api.require_admin
@callback
def plug_power_sensors(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, message: dict[str, Any]
) -> None:
    connection.send_result(
        message["id"],
        {
            "sensors": power_sensors_of_plugs(hass, message[PLUGS]),
            "from_switches": power_from_switches(hass, message.get("switch_id"), message[PLUGS], message[VIRTUAL_SWITCHES]),
        },
    )


@websocket_api.websocket_command(
    {
        vol.Required("type"): SUGGEST_RUNNING,
        vol.Required(POWER_SENSORS): vol.All([cv.entity_id], vol.Length(min=1)),
        vol.Optional("days", default=USUAL_PERIOD_DAYS): vol.All(int, vol.Range(min=SHORTEST_PERIOD_DAYS, max=LONGEST_PERIOD_DAYS)),
    }
)
@websocket_api.require_admin
@websocket_api.async_response
async def suggest_when_running(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, message: dict[str, Any]
) -> None:
    connection.send_result(message["id"], asdict(await power_so_far(hass, message[POWER_SENSORS], message["days"])))


@websocket_api.websocket_command(
    {vol.Required("type"): ADD_SWITCH, vol.Required("settings"): NEW_SWITCH_SETTINGS}
)
@websocket_api.require_admin
@callback
def add_switch(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, message: dict[str, Any]
) -> None:
    """Check the answers like the Add form does. Problems go back by field, to show beside it."""
    problems = problems_with(hass, message["settings"], ADDING_A_NEW_SWITCH)
    if problems:
        connection.send_result(message["id"], describe_problems(problems))
        return
    settings = settings_with(hass, message["settings"], ADDING_A_NEW_SWITCH)
    new_switch = ConfigSubentry(
        data=MappingProxyType(settings),
        subentry_type=VIRTUAL_SWITCH,
        title=settings[NAME],
        unique_id=None,
    )
    (roleplug,) = roleplug_entries(hass)
    hass.config_entries.async_add_subentry(roleplug, new_switch)
    connection.send_result(message["id"], {"switch_id": new_switch.subentry_id})


def describe_problems(problems: Problems) -> dict[str, dict[str, str]]:
    """The answer when something couldn't be saved: each field's problem, and what to fill in in its text."""
    return {"problems": problems.by_field, **({"words": problems.words} if problems.words else {})}


# ── Changing a switch from its page ───────────────────────────────────────
@websocket_api.websocket_command(
    {vol.Required("type"): UPDATE_SWITCH, vol.Required("switch_id"): str, vol.Required("settings"): CHANGED_SETTINGS}
)
@websocket_api.require_admin
@callback
def update_switch(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, message: dict[str, Any]
) -> None:
    """Keep every other setting; replace the ones sent. Problems go back by field, as for the Add.
    A plug another in-service switch is using comes back with who's in the way, so the page can
    offer to take them out of service first."""
    switch_id = message["switch_id"]
    saved = next((s for s in saved_switches(hass) if s.subentry_id == switch_id), None)
    if saved is None:
        connection.send_error(message["id"], websocket_api.ERR_NOT_FOUND, "That virtual switch no longer exists.")
        return
    changes = message["settings"]
    problems = save_changes(hass, saved, changes)
    if problems:
        in_the_way = [
            {"id": other.switch_id, "name": other.name,
             "in_service_entity_id": entity_id_of(hass, other.switch_id, IN_SERVICE, SHOW_AS_SWITCH)}
            for other in switches_to_take_out_of_service(
                plugs_for_sharing(hass, changes[PLUGS]), summaries_of_other_switches(hass, switch_id)
            )
        ] if problems.by_field.get(PLUGS) == PLUG_IS_IN_SERVICE_ELSEWHERE else []
        connection.send_result(message["id"], {**describe_problems(problems), **({"in_the_way": in_the_way} if in_the_way else {})})
        return
    connection.send_result(message["id"], {"saved": True})


# ── Changing the entity ids ────────────────────────────────────────
@websocket_api.websocket_command({vol.Required("type"): ENTITY_ID_CHANGES, vol.Required("switch_id"): str})
@websocket_api.require_admin
@websocket_api.async_response
async def entity_id_changes(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, message: dict[str, Any]
) -> None:
    await wait_until_restarted(hass)
    endings = endings_of(hass, message["switch_id"])
    if not endings:
        connection.send_error(message["id"], websocket_api.ERR_NOT_FOUND, "That virtual switch no longer exists.")
        return
    used_by = {
        user["entity_id"]: user for entity_id in endings for user in automations_and_scripts_using(hass, entity_id)
    }
    connection.send_result(
        message["id"],
        {
            "suggested": suggested_id(hass, message["switch_id"]),
            "entities": [{"now": entity_id, "ending": ending} for entity_id, ending in endings.items()],
            "used_by": list(used_by.values()),
            "node_red": node_red_is_set_up(hass),
        },
    )


@websocket_api.websocket_command(
    {vol.Required("type"): CHANGE_ENTITY_IDS, vol.Required("switch_id"): str, vol.Required("chosen"): str}
)
@websocket_api.require_admin
@websocket_api.async_response
async def change_the_entity_ids(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, message: dict[str, Any]
) -> None:
    await wait_until_restarted(hass)
    if not endings_of(hass, message["switch_id"]):
        connection.send_error(message["id"], websocket_api.ERR_NOT_FOUND, "That virtual switch no longer exists.")
        return
    problem = change_entity_ids(hass, message["switch_id"], message["chosen"])
    connection.send_result(message["id"], problem or {"saved": True})


# ── Texts shared with the forms ───────────────────────────────────────────
@websocket_api.websocket_command({vol.Required("type"): TEXTS, vol.Optional("language"): str})
@websocket_api.require_admin
@websocket_api.async_response
async def texts(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, message: dict[str, Any]
) -> None:
    language = message.get("language") or hass.config.language
    connection.send_result(message["id"], {"texts": await shared_texts(hass, language)})


# ── The Plugs tab ─────────────────────────────────────────────────────────
@websocket_api.websocket_command({"type": LIST_PLUGS})
@websocket_api.require_admin
@callback
def list_plugs(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, message: dict[str, Any]
) -> None:
    connection.send_result(message["id"], {"plugs": describe_every_plug(hass), "node_red": node_red_is_set_up(hass)})


@websocket_api.websocket_command(
    {vol.Required("type"): SET_ASSIGNABLE, vol.Required("entity_id"): cv.entity_id, vol.Required("assignable"): bool}
)
@websocket_api.require_admin
@websocket_api.async_response
async def set_assignable(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, message: dict[str, Any]
) -> None:
    await plug_choices(hass).set_assignable(message["entity_id"], message["assignable"])
    connection.send_result(message["id"], {"saved": True})


@websocket_api.websocket_command(
    {vol.Required("type"): MOVE_AUTOMATION, vol.Required("switch_id"): str, vol.Required("config"): dict}
)
@websocket_api.require_admin
@callback
def move_automation(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, message: dict[str, Any]
) -> None:
    """What would change if this automation or script used the virtual switch instead of its plugs.
    Changes nothing: the page got the settings from Home Assistant's own editor."""
    switch = running_switch_of(hass, message["switch_id"])
    entity_id = next(iter(entity_ids_of_switches(hass, [message["switch_id"]])), None)
    if switch is None or entity_id is None:
        connection.send_error(message["id"], websocket_api.ERR_NOT_FOUND, "That virtual switch no longer exists.")
        return
    registry = entity_registry.async_get(hass)
    plugs = {plug: registered.id if (registered := registry.async_get(plug)) else None for plug in switch.plugs}
    moved = point_at_switch(message["config"], plugs, entity_id, settings_passed_on(switch.can_dim, switch.can_fade))
    moves = [
        {
            "verb": move.verb,
            "settings": move.settings,
            "plugs": [name_of_plug(hass, plug) for plug in move.plugs],
            "also": sorted(
                name_of_plug(hass, plug) for plug in set(switch.plugs_for_sharing) - set(plugs_for_sharing(hass, list(move.plugs)))
            ),
        }
        for move in moved.moves
    ]
    connection.send_result(message["id"], {"config": moved.config, "moves": moves, "still_used_in": moved.still_used_in})


@websocket_api.websocket_command(
    {vol.Required("type"): ADD_SCHEDULE_CHECK, vol.Required("switch_id"): str, vol.Required("config"): dict}
)
@websocket_api.require_admin
@callback
def add_schedule_check(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, message: dict[str, Any]
) -> None:
    """What would change if this automation or script checked the Automatic schedule. Changes nothing."""
    entity_id = next(iter(entity_ids_of_switches(hass, [message["switch_id"]])), None)
    schedule = entity_id_of(hass, message["switch_id"], AUTOMATIC_SCHEDULE, ENTITY_PLATFORM_OF[AUTOMATIC_SCHEDULE])
    if entity_id is None or schedule is None:
        connection.send_error(message["id"], websocket_api.ERR_NOT_FOUND, "That virtual switch no longer has an Automatic schedule switch.")
        return
    added = add_check(message["config"], with_registry_id(hass, entity_id), with_registry_id(hass, schedule))
    connection.send_result(message["id"], {
        "config": added.config, "waits": added.waits, "why_not": added.why_not,
        "also": sorted((what_it_does(hass, each) for each in added.also), key=lambda each: each["name"].casefold()),
    })


def what_it_does(hass: HomeAssistant, thing: str) -> dict[str, Any]:
    """An entity's name. An action, such as notify.phone, stays as it is.
    is_phrase: its name is often a whole phrase, so the page sets it apart in a sentence."""
    entity_id = entity_registry.async_resolve_entity_id(entity_registry.async_get(hass), thing) or thing
    state = hass.states.get(entity_id)
    return {"name": state.name if state else entity_id, "is_phrase": bool(state) and entity_id.partition(".")[0] in NAMED_WITH_A_PHRASE}


@websocket_api.websocket_command({vol.Required("type"): MOVED_AUTOMATIONS})
@websocket_api.require_admin
@callback
def list_moved(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, message: dict[str, Any]
) -> None:
    connection.send_result(message["id"], {"moved": moved_automations(hass).everything()})


@websocket_api.websocket_command(
    {
        vol.Required("type"): REMEMBER_MOVE,
        vol.Required("kind"): AUTOMATION_OR_SCRIPT,
        vol.Required("config_id"): str,
        vol.Required("name"): str,
        vol.Required("switch_name"): str,
        vol.Required("before"): dict,
        vol.Required("after"): dict,
        vol.Optional("added_check", default=False): bool,
    }
)
@websocket_api.require_admin
@websocket_api.async_response
async def remember_move(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, message: dict[str, Any]
) -> None:
    await moved_automations(hass).remember(
        message["kind"], message["config_id"], message["name"], message["switch_name"], message["before"], message["after"],
        message["added_check"],
    )
    connection.send_result(message["id"], {"saved": True})


@websocket_api.websocket_command(
    {
        vol.Required("type"): FORGET_MOVE,
        vol.Required("kind"): AUTOMATION_OR_SCRIPT,
        vol.Required("config_id"): str,
        vol.Optional("only_last", default=False): bool,
    }
)
@websocket_api.require_admin
@websocket_api.async_response
async def forget_move(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, message: dict[str, Any]
) -> None:
    """only_last: Home Assistant refused the last change, but earlier ones can still be undone."""
    moved = moved_automations(hass)
    await (moved.was_not_saved if message["only_last"] else moved.forget)(message["kind"], message["config_id"])
    connection.send_result(message["id"], {"saved": True})


# ── The Energy dashboard ──────────────────────────────────────────────────
@websocket_api.websocket_command({vol.Required("type"): ENERGY_COUNTED_TWICE})
@websocket_api.require_admin
@websocket_api.async_response
async def counted_twice_now(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, message: dict[str, Any]
) -> None:
    connection.send_result(message["id"], {"counted_twice": await energy_counted_twice(hass)})


# ── Deleting a switch from its page ───────────────────────────────────────
@websocket_api.websocket_command({vol.Required("type"): DELETE_SWITCH, vol.Required("switch_id"): str})
@websocket_api.require_admin
@callback
def delete_switch(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, message: dict[str, Any]
) -> None:
    """The same as deleting it in Devices & services: its device and entities go too."""
    (roleplug,) = roleplug_entries(hass)
    if message["switch_id"] not in roleplug.subentries:
        connection.send_error(message["id"], websocket_api.ERR_NOT_FOUND, "That virtual switch no longer exists.")
        return
    hass.config_entries.async_remove_subentry(roleplug, message["switch_id"])
    connection.send_result(message["id"], {"deleted": True})
