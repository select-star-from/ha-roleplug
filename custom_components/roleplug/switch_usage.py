"""Which Home Assistant automations and scripts use an entity.

WHAT THIS DOES
    For the switch's page: lists the automations and scripts that mention an
    entity anywhere (trigger, condition or action), each with the address of its
    editor. Home Assistant's own "Related" lists come from the same place.
    For its Automatic schedule: those that check it, and those that switch the
    virtual switch without checking it, so pausing doesn't stop them.
    For the Plugs tab: those that switch the plug apart from those that only watch it.
READS
    Home Assistant's automations and scripts, and their states (for names and ids).
WRITES
    Nothing.

Node-RED flows aren't here: they live inside Node-RED. See node_red.py.
"""

from typing import Any, TypedDict

from homeassistant.components.automation import automations_with_entity
from homeassistant.components.script import scripts_with_entity
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry

from .move_automations import checks, switches_a_plug

AUTOMATION = "automation"
SCRIPT = "script"
AUTOMATION_EDITOR = "/config/automation/edit/"
SCRIPT_EDITOR = "/config/script/edit/"
CONFIG_ID = "id"
"""An automation's own id (from automations.yaml), which its editor's address uses."""
FRIENDLY_NAME = "friendly_name"


class User(TypedDict):
    """An automation or script that uses an entity."""

    entity_id: str
    name: str
    kind: str
    edit_path: str | None
    """None if it has no editor page."""


def automations_and_scripts_using(hass: HomeAssistant, entity_id: str) -> list[User]:
    """Automations first, then scripts, each sorted by name."""
    automations = [describe(hass, found, AUTOMATION) for found in automations_with_entity(hass, entity_id)]
    scripts = [describe(hass, found, SCRIPT) for found in scripts_with_entity(hass, entity_id)]
    return in_order([*automations, *scripts])


def in_order(users: list[User]) -> list[User]:
    return sorted(users, key=lambda user: (user["kind"] != AUTOMATION, str(user["name"]).casefold()))


def switching_and_watching(hass: HomeAssistant, plug: str) -> tuple[list[User], list[User]]:
    """Those that switch the plug, and those that only have it in a trigger or a condition."""
    plugs = with_registry_id(hass, plug)

    def switches_it(user: User) -> bool:
        settings = settings_of_user(hass, user)
        return not settings or switches_a_plug(settings, plugs)  # can't tell: better to say so

    users = [(user, switches_it(user)) for user in automations_and_scripts_using(hass, plug)]
    return [user for user, switches in users if switches], [user for user, switches in users if not switches]


def checking_and_ignoring(
    hass: HomeAssistant, switch: str, schedule: str
) -> tuple[list[User], list[User]]:
    """Those that check the Automatic schedule, and those that switch the virtual switch without checking it.
    Found by the switch as well as the schedule: Home Assistant doesn't look inside template conditions."""
    switches, schedules = with_registry_id(hass, switch), with_registry_id(hass, schedule)
    checking, ignoring = [], []
    mention_schedule = automations_and_scripts_using(hass, schedule)
    use_switch = automations_and_scripts_using(hass, switch)
    for user in in_order([*mention_schedule, *(each for each in use_switch if each not in mention_schedule)]):
        settings = settings_of_user(hass, user)
        if checks(settings, schedules) if settings else user in mention_schedule:
            checking.append(user)
        elif settings and switches_a_plug(settings, switches):
            ignoring.append(user)
    return checking, ignoring


def with_registry_id(hass: HomeAssistant, entity_id: str) -> dict[str, str | None]:
    """Picked by device in the editor, it's named by its registry id."""
    registered = entity_registry.async_get(hass).async_get(entity_id)
    return {entity_id: registered.id if registered else None}


def settings_of_user(hass: HomeAssistant, user: User) -> dict[str, Any] | None:
    """The automation or script as written, with a blueprint filled in. None if it can't be read."""
    component = hass.data.get(user["kind"])
    entity = component.get_entity(user["entity_id"]) if component else None
    return getattr(entity, "raw_config", None)


def describe(hass: HomeAssistant, entity_id: str, kind: str) -> User:
    state = hass.states.get(entity_id)
    attributes = state.attributes if state else {}
    return {
        "entity_id": entity_id,
        "name": attributes.get(FRIENDLY_NAME, entity_id),
        "kind": kind,
        "edit_path": editor_of(entity_id, kind, attributes.get(CONFIG_ID)),
    }


def editor_of(entity_id: str, kind: str, config_id: str | None) -> str | None:
    """Where to edit it. An automation without an id (written by hand in YAML) has no editor page."""
    if kind == SCRIPT:
        return SCRIPT_EDITOR + entity_id.split(".", 1)[1]
    return AUTOMATION_EDITOR + config_id if config_id else None
