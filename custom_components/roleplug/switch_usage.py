"""Which Home Assistant automations and scripts use an entity.

WHAT THIS DOES
    For the switch's page: lists the automations and scripts that mention an
    entity anywhere (trigger, condition or action), each with the address of its
    editor. Used twice: for the switch itself ("used by"), and for its Automatic
    schedule toggle ("checked by"). Home Assistant's own "Related" lists come from
    the same place.
READS
    Home Assistant's automations and scripts, and their states (for names and ids).
WRITES
    Nothing.

Node-RED flows aren't here: they live inside Node-RED. See node_red.py.
"""

from homeassistant.components.automation import automations_with_entity
from homeassistant.components.script import scripts_with_entity
from homeassistant.core import HomeAssistant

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
