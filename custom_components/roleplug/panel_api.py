"""What the RolePlug page in the sidebar can ask Home Assistant for.

WHAT THIS DOES
    "roleplug/switches": every virtual switch, with what the page shows about it
        (name, entity ids, switch or light, area, plugs, icon, device). The page reads
        live on/off state itself, straight from Home Assistant, so it never goes stale.
    "roleplug/switch": one switch's page: its entities, settings, plugs and who shares
        them, the automations and scripts that use it, and whether Node-RED is set up.
    "roleplug/add_choices": what the guided Add can offer: plugs, areas, names taken.
    "roleplug/assign_choices": which virtual switches and plugs can be assigned, given the
        answers so far, and why not (assign_choices.py).
    "roleplug/plug_power_sensors": the power sensors that belong to the chosen plugs.
    "roleplug/add_switch": save a new virtual switch, after the same checks the forms use.
    "roleplug/delete_switch": delete a virtual switch and everything it made.
    "roleplug/texts": the explanations, word for word as Home Assistant's own forms show
        them (strings.json), so the page never repeats them in its own words.
    "roleplug/update_switch": save changes made on a switch's page, after the same checks.
        Show as can't change: it decides the entity id.
    "roleplug/plugs": the Plugs tab: every plug from its own side (plug_overview.py), and
        whether Node-RED is set up.
    "roleplug/set_assignable": whether a plug is offered when choosing plugs (plug_choices.py).
    "roleplug/pause_question": before turning off a group's Automatic schedule: which switches
        would be paused too, and the answers saved last time.
    "roleplug/pause": save the answers and turn it off (saved_schedules.py).
    Admins only, like the page itself.
READS
    The saved switches, the entity, device and area registries, the plugs' states.
WRITES
    A new, changed or deleted virtual switch (a sub-entry of RolePlug); __init__.py
    then starts, restarts or removes it. Which plugs are assignable. A group's answers
    about pausing.
"""

from types import MappingProxyType
from typing import Any

import voluptuous as vol
from homeassistant.components import websocket_api
from homeassistant.config_entries import ConfigSubentry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import area_registry, device_registry
from homeassistant.helpers import config_validation as cv

from .device_contents import (
    AUTOMATIC_SCHEDULE,
    ENERGY,
    ENTITY_PLATFORM_OF,
    IN_SERVICE,
    POWER,
    RUNNING,
    THE_SWITCH,
    platform_of_the_switch,
)
from homeassistant.util import dt as dt_util

from .node_red import node_red_is_set_up
from .season_dates import next_change
from .plug_choices import plug_choices, plugs_on_offer
from .assign_choices import assign_choices, check_tree, describe_chains_above, only_existing
from .plug_overview import describe_every_plug
from .group_members import is_group, plugs_for_sharing
from .real_plugs import leads_back_to
from .saved_schedules import PAUSE_EXCEPTIONS, PAUSE_SWITCHES, saved_schedules
from .shared_texts import shared_texts
from .plug_sharing import switches_sharing_plugs, switches_to_take_out_of_service
from .switch_usage import automations_and_scripts_using
from .other_virtual_switches import (
    entity_id_of,
    name_of,
    names_of_other_switches,
    roleplug_entries,
    running_switch_of,
    running_switches,
    saved_switches,
    summaries_of_other_switches,
)
from .plug_power_sensors import power_sensors_of_plugs
from .settings_keys import (
    IN_SERVICE_FROM,
    IN_SERVICE_UNTIL,
    AREA,
    DEFAULT_SETTINGS,
    DOMAIN,
    HIGHEST_RUNNING_ABOVE_WATTS,
    HIGHEST_RUNNING_FOR_SECONDS,
    ICON,
    LOWEST_RUNNING_ABOVE_WATTS,
    LOWEST_RUNNING_FOR_SECONDS,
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
    TRACK_ENERGY,
    TRACK_RUNNING,
    VIRTUAL_SWITCH,
    VIRTUAL_SWITCHES,
)
from .setup_checks import PLUG_IS_IN_SERVICE_ELSEWHERE, check_basics, check_power, check_season, check_shared_plugs

LIST_SWITCHES = f"{DOMAIN}/switches"
SWITCH_DETAILS = f"{DOMAIN}/switch"
ADD_CHOICES = f"{DOMAIN}/add_choices"
ASSIGN_CHOICES = f"{DOMAIN}/assign_choices"
PLUG_POWER_SENSORS = f"{DOMAIN}/plug_power_sensors"
ADD_SWITCH = f"{DOMAIN}/add_switch"
PAUSE_QUESTION = f"{DOMAIN}/pause_question"
PAUSE = f"{DOMAIN}/pause"
UPDATE_SWITCH = f"{DOMAIN}/update_switch"
DELETE_SWITCH = f"{DOMAIN}/delete_switch"
TEXTS = f"{DOMAIN}/texts"
LIST_PLUGS = f"{DOMAIN}/plugs"
SET_ASSIGNABLE = f"{DOMAIN}/set_assignable"
ADDING_A_NEW_SWITCH = None
"""While adding there is no "this switch" yet, so every saved switch counts as "other"."""

NEW_SWITCH_SETTINGS = vol.Schema(
    {
        vol.Required(NAME): cv.string,
        vol.Required(SHOW_AS): vol.In(SHOW_AS_CHOICES),
        vol.Optional(AREA): cv.string,
        vol.Optional(ICON): cv.icon,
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
        vol.Required(SCHEDULE_SWITCH): cv.boolean,
        vol.Optional(IN_SERVICE_FROM): cv.string,
        vol.Optional(IN_SERVICE_UNTIL): cv.string,
    }
)
"""Everything the guided Add sends: the same settings the Add form saves."""

CLEARABLE = (AREA, ICON, POWER_SENSORS, IN_SERVICE_FROM, IN_SERVICE_UNTIL)
"""Optional settings a change can remove, by sending None (or, for the power sensors, an empty list)."""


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
        list_switches, switch_details, add_choices, assign_choices_now, plug_power_sensors, add_switch, update_switch, delete_switch, texts,
        list_plugs, set_assignable, pause_question, pause,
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


def device_of(hass: HomeAssistant, switch_id: str):
    devices = device_registry.async_get(hass)
    for entry in roleplug_entries(hass):
        device = devices.async_get_device_by_identifier((DOMAIN, switch_id), entry.entry_id)
        if device:
            return device
    return None


def describe_switch(hass: HomeAssistant, saved) -> dict[str, Any]:
    """What the list shows about one switch."""
    settings = {**DEFAULT_SETTINGS, **saved.data}
    device = device_of(hass, saved.subentry_id)
    area_id = device.area_id if device else settings.get(AREA)
    area = area_registry.async_get(hass).async_get_area(area_id) if area_id else None
    return {
        "id": saved.subentry_id,
        "name": name_of(saved),
        "entity_id": entity_id_of(hass, saved.subentry_id, THE_SWITCH, platform_of_the_switch(settings)),
        "in_service_entity_id": entity_id_of(hass, saved.subentry_id, IN_SERVICE, SHOW_AS_SWITCH),
        "show_as": settings.get(SHOW_AS, SHOW_AS_SWITCH),
        "plugs": list(settings.get(PLUGS, [])),
        "switch_count": len(only_existing(hass, settings.get(VIRTUAL_SWITCHES, []))),
        "area": area.name if area else None,
        "icon": settings.get(ICON),
        "device_id": device.id if device else None,
        "track_running": bool(settings[TRACK_RUNNING]),
        "track_energy": bool(settings[TRACK_ENERGY]),
    }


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


def describe_one_switch_fully(hass: HomeAssistant, saved) -> dict[str, Any]:
    switch_id = saved.subentry_id
    settings = {**DEFAULT_SETTINGS, **saved.data}
    described = describe_switch(hass, saved)
    entities = {
        key: entity_id_of(hass, switch_id, key, ENTITY_PLATFORM_OF[key])
        for key in (AUTOMATIC_SCHEDULE, RUNNING, POWER, ENERGY)
    }
    others = summaries_of_other_switches(hass, switch_id)
    in_service_entity_of = {
        other.switch_id: entity_id_of(hass, other.switch_id, IN_SERVICE, SHOW_AS_SWITCH) for other in others
    }
    plugs = [
        {
            "entity_id": plug,
            "is_group": is_group(hass, plug),
            "loops_back": leads_back_to(hass, switch_id, plug),
            "shared_with": [
                {"id": other.switch_id, "name": other.name, "in_service_entity_id": in_service_entity_of[other.switch_id]}
                for other in switches_sharing_plugs(plugs_for_sharing(hass, [plug]), others)
            ],
        }
        for plug in described["plugs"]
    ]
    described_switches = {each["id"]: each for each in describe_every_switch(hass)}
    schedule = entities[AUTOMATIC_SCHEDULE]
    return {
        **described,
        "entities": entities,
        "settings": {
            key: settings.get(key)
            for key in (
                SHOWS_ON_WHEN, POWER_SENSORS, RUNNING_ABOVE_WATTS, RUNNING_FOR_SECONDS, SCHEDULE_SWITCH, AREA,
                IN_SERVICE_FROM, IN_SERVICE_UNTIL,
            )
        },
        "plugs": plugs,
        "virtual_switches": [
            described_switches[inside]
            for inside in only_existing(hass, settings.get(VIRTUAL_SWITCHES, []))
        ],
        "groups_above": describe_chains_above(hass, switch_id),
        "used_by": automations_and_scripts_using(hass, described["entity_id"]) if described["entity_id"] else [],
        "schedule_checked_by": automations_and_scripts_using(hass, schedule) if schedule else [],
        "node_red": node_red_is_set_up(hass),
        "next_date_change": next_date_change(settings),
    }


def next_date_change(settings: dict[str, Any]) -> dict[str, Any] | None:
    """In service by date: the next day In service changes, {day: "2027-01-07", in_service: False}."""
    coming = next_change(dt_util.now().date(), settings.get(IN_SERVICE_FROM), settings.get(IN_SERVICE_UNTIL))
    return {"day": coming.day.isoformat(), "in_service": coming.in_service} if coming else None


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


@websocket_api.websocket_command(
    {vol.Required("type"): PLUG_POWER_SENSORS, vol.Required(PLUGS): [cv.entity_id]}
)
@websocket_api.require_admin
@callback
def plug_power_sensors(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, message: dict[str, Any]
) -> None:
    connection.send_result(message["id"], {"sensors": power_sensors_of_plugs(hass, message[PLUGS])})


@websocket_api.websocket_command(
    {vol.Required("type"): ADD_SWITCH, vol.Required("settings"): NEW_SWITCH_SETTINGS}
)
@websocket_api.require_admin
@callback
def add_switch(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, message: dict[str, Any]
) -> None:
    """Check the answers like the Add form does. Problems go back by field, to show beside it."""
    settings = {**DEFAULT_SETTINGS, **message["settings"]}
    settings[NAME] = settings[NAME].strip()
    settings[VIRTUAL_SWITCHES] = only_existing(hass, settings.get(VIRTUAL_SWITCHES, []))
    in_tree = check_tree(hass, ADDING_A_NEW_SWITCH, settings[NAME], settings[PLUGS], settings[VIRTUAL_SWITCHES])
    problems = {
        **({in_tree.field: in_tree.problem} if in_tree else {}),
        **check_basics(settings[NAME], names_of_other_switches(hass, ADDING_A_NEW_SWITCH)),
        **check_power(settings[TRACK_RUNNING], settings[TRACK_ENERGY], settings.get(POWER_SENSORS)),
        **check_season(settings.get(IN_SERVICE_FROM), settings.get(IN_SERVICE_UNTIL)),
    }
    if problems:
        connection.send_result(message["id"], {"problems": problems, **({"words": in_tree.words} if in_tree else {})})
        return
    new_switch = ConfigSubentry(
        data=MappingProxyType(settings),
        subentry_type=VIRTUAL_SWITCH,
        title=settings[NAME],
        unique_id=None,
    )
    (roleplug,) = roleplug_entries(hass)
    hass.config_entries.async_add_subentry(roleplug, new_switch)
    connection.send_result(message["id"], {"switch_id": new_switch.subentry_id})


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
    settings = {**DEFAULT_SETTINGS, **saved.data, **message["settings"]}
    for key in CLEARABLE:
        if settings.get(key) in (None, []):
            settings.pop(key, None)
    settings[NAME] = settings[NAME].strip()
    others = summaries_of_other_switches(hass, switch_id)
    me = running_switch_of(hass, switch_id)
    real_plugs = plugs_for_sharing(hass, settings[PLUGS])
    # The plugs it has already may clash if a group was edited; that mustn't stop a new name being saved.
    plugs_changed = set(settings[PLUGS]) != set(saved.data.get(PLUGS, []))
    settings[VIRTUAL_SWITCHES] = only_existing(hass, settings.get(VIRTUAL_SWITCHES, []))
    switches_changed = set(settings[VIRTUAL_SWITCHES]) != set(only_existing(hass, saved.data.get(VIRTUAL_SWITCHES, [])))
    in_tree = (
        check_tree(hass, switch_id, settings[NAME], settings[PLUGS], settings[VIRTUAL_SWITCHES])
        if plugs_changed or switches_changed
        else None
    )
    problems = {
        **check_basics(settings[NAME], names_of_other_switches(hass, switch_id)),
        **(check_shared_plugs(real_plugs, bool(me and me.in_service), others) if plugs_changed else {}),
        **({in_tree.field: in_tree.problem} if in_tree else {}),
        **check_power(settings[TRACK_RUNNING], settings[TRACK_ENERGY], settings.get(POWER_SENSORS)),
        **check_season(settings.get(IN_SERVICE_FROM), settings.get(IN_SERVICE_UNTIL)),
    }
    if problems:
        in_the_way = [
            {"id": other.switch_id, "name": other.name,
             "in_service_entity_id": entity_id_of(hass, other.switch_id, IN_SERVICE, SHOW_AS_SWITCH)}
            for other in switches_to_take_out_of_service(real_plugs, others)
        ] if problems.get(PLUGS) == PLUG_IS_IN_SERVICE_ELSEWHERE else []
        connection.send_result(
            message["id"],
            {
                "problems": problems,
                **({"in_the_way": in_the_way} if in_the_way else {}),
                **({"words": in_tree.words} if in_tree else {}),
            },
        )
        return
    (roleplug,) = roleplug_entries(hass)
    hass.config_entries.async_update_subentry(roleplug, saved, title=settings[NAME], data=settings)
    connection.send_result(message["id"], {"saved": True})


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


# ── Pausing a group ───────────────────────────────────────────────────────
@websocket_api.websocket_command({vol.Required("type"): PAUSE_QUESTION, vol.Required("switch_id"): str})
@websocket_api.require_admin
@callback
def pause_question(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, message: dict[str, Any]
) -> None:
    """Asked at that moment, not when the page opened: who's paused may have changed since."""
    switch_id = message["switch_id"]
    running = running_switches(hass)
    if switch_id not in running:
        connection.send_error(message["id"], websocket_api.ERR_NOT_FOUND, "That virtual switch no longer exists.")
        return
    schedules = saved_schedules(hass)
    question = schedules.question(switch_id)
    can_pause = {each for each, found in running.items() if found.settings[SCHEDULE_SWITCH]}

    def names(switch_ids: list[str]) -> list[str]:
        return [running[each].name for each in switch_ids]

    saved = schedules.schedules[switch_id]
    connection.send_result(
        message["id"],
        {
            "would_pause": names([each for each in question.would_pause if each in can_pause]),
            "on_their_own": names([each for each in question.on_their_own if each in can_pause]),
            "cannot_pause": names([each for each in question.would_pause if each not in can_pause]),
            PAUSE_SWITCHES: saved.pause_switches is not False,
            PAUSE_EXCEPTIONS: saved.pause_exceptions is not False,
        },
    )


@websocket_api.websocket_command(
    {
        vol.Required("type"): PAUSE,
        vol.Required("switch_id"): str,
        vol.Required(PAUSE_SWITCHES): bool,
        vol.Optional(PAUSE_EXCEPTIONS): bool,
    }
)
@websocket_api.require_admin
@websocket_api.async_response
async def pause(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, message: dict[str, Any]
) -> None:
    if message["switch_id"] not in running_switches(hass):
        connection.send_error(message["id"], websocket_api.ERR_NOT_FOUND, "That virtual switch no longer exists.")
        return
    await saved_schedules(hass).answer_and_turn_off(
        message["switch_id"], message[PAUSE_SWITCHES], message.get(PAUSE_EXCEPTIONS)
    )
    connection.send_result(message["id"], {"paused": True})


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
