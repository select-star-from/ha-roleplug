"""Which Home Assistant automations and scripts use an entity.

WHAT THIS DOES
    For the switch's page: lists the automations and scripts that mention an
    entity anywhere (trigger, condition or action), each with the address of its
    editor. Used twice: for the switch itself ("used by"), and for its Automatic
    schedule toggle ("checked by"). Home Assistant's own "Related" lists come from
    the same place.
    For the Plugs tab: those that switch the plug apart from those that only watch it.
READS
    Home Assistant's automations and scripts, and their states (for names and ids).
WRITES
    Nothing.

Node-RED flows aren't here: they live inside Node-RED. See node_red.py.
"""

from homeassistant.components.automation import automations_with_entity
from homeassistant.components.script import scripts_with_entity
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry

from .move_automations import switches_a_plug

AUTOMATION = "automation"
SCRIPT = "script"
AUTOMATION_EDITOR = "/config/automation/edit/"
SCRIPT_EDITOR = "/config/script/edit/"
CONFIG_ID = "id"
"""An automation's own id (from automations.yaml), which its editor's address uses."""
FRIENDLY_NAME = "friendly_name"


def automations_and_scripts_using(hass: HomeAssistant, entity_id: str) -> list[dict[str, str | None]]:
    """Automations first, then scripts, each sorted by name."""
    automations = [describe(hass, found, AUTOMATION) for found in automations_with_entity(hass, entity_id)]
    scripts = [describe(hass, found, SCRIPT) for found in scripts_with_entity(hass, entity_id)]

    def by_name(item: dict[str, str | None]) -> str:
        return str(item["name"]).casefold()

    return sorted(automations, key=by_name) + sorted(scripts, key=by_name)


def switching_and_watching(hass: HomeAssistant, plug: str) -> tuple[list[dict[str, str | None]], list[dict[str, str | None]]]:
    """Those that switch the plug, and those that only have it in a trigger or a condition."""
    registered = entity_registry.async_get(hass).async_get(plug)
    plugs = {plug: registered.id if registered else None}

    def switches_it(user: dict[str, str | None]) -> bool:
        component = hass.data.get(user["kind"])
        entity = component.get_entity(user["entity_id"]) if component else None
        settings = getattr(entity, "raw_config", None)
        return not settings or switches_a_plug(settings, plugs)  # can't tell: better to say so

    users = [(user, switches_it(user)) for user in automations_and_scripts_using(hass, plug)]
    return [user for user, switches in users if switches], [user for user, switches in users if not switches]


def describe(hass: HomeAssistant, entity_id: str, kind: str) -> dict[str, str | None]:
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
