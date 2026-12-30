"""Point an automation or script at a virtual switch instead of its plugs.  (pure: no Home Assistant imports)

WHAT THIS DOES
    Takes an automation as Home Assistant's editor saves it, and returns a copy in which every action
    that turns one of the plugs on or off does that to the virtual switch. Works at any depth: in
    choose, if, repeat and parallel, and for actions picked by device in the editor.
    Only on, off and toggle, with a brightness or a fade when the virtual switch passes those on. Triggers and conditions stay as they are: an automation that
    starts when someone presses the plug's button should keep doing that. So do templates, actions
    with other settings, such as a color, and blueprints. What stays is listed, to check by hand.
    Also says whether an automation switches a plug at all, or only reads it, and whether it checks
    a switch such as an Automatic schedule.
READS
    The automation or script passed in. It isn't changed.
WRITES
    Nothing. Returns the copy.
"""

import re
from collections.abc import Iterable, Iterator
from copy import deepcopy
from dataclasses import dataclass, field
from typing import Any

from .settings_keys import SWITCHABLE_PLUG_DOMAINS

VERBS = ("turn_on", "turn_off", "toggle")
ANY_DOMAIN = "homeassistant"
"""homeassistant.turn_on takes switches and lights together."""

ACTION_KEYS = ("action", "service")
"""New and old name for the same thing. Home Assistant accepts both."""
STEPS_IN = ("actions", "action", "sequence", "then", "else", "default", "parallel", "choose", "repeat")
"""Where steps are found inside an automation, a script or another step."""
TARGET, DATA, DATA_TEMPLATE, ENTITY_ID = "target", "data", "data_template", "entity_id"
TEMPLATE = "{"
LIGHT = "light"
BRIGHTNESS_SETTINGS = frozenset({"brightness", "brightness_pct"})
"""Not brightness_step: that counts from the plug's own level, which the virtual light may not share."""
FADE_SETTINGS = frozenset({"transition"})
DEVICE_ID, DOMAIN, TYPE = "device_id", "domain", "type"
DEVICE_STEP = {DEVICE_ID, DOMAIN, ENTITY_ID, TYPE}
KEPT_FROM_A_DEVICE_STEP = ("alias", "enabled", "continue_on_error")

IN_TRIGGER, IN_CONDITION, IN_ACTION, IN_BLUEPRINT = "trigger", "condition", "action", "blueprint"
PLACES = {
    **dict.fromkeys(("triggers", "trigger", "wait_for_trigger"), IN_TRIGGER),
    **dict.fromkeys(("conditions", "condition", "if", "while", "until"), IN_CONDITION),
    "use_blueprint": IN_BLUEPRINT,
}
ONLY_WORDS = ("id", "alias", "description")
"""A plug named here changes nothing."""


@dataclass(frozen=True)
class Move:
    """One action that will switch the virtual switch."""

    verb: str
    plugs: tuple[str, ...]
    """The ones it switches now."""
    settings: dict[str, Any] = field(default_factory=dict)
    """Passed on as they are, e.g. {"brightness_pct": 40}."""


@dataclass(frozen=True)
class Target:
    """The virtual switch to use instead."""

    entity_id: str
    passes_on: frozenset[str]

    def takes(self, settings: dict[str, Any]) -> bool:
        return not settings or (domain_of(self.entity_id) == LIGHT and set(settings) <= self.passes_on)


@dataclass
class Moved:
    config: dict[str, Any]
    moves: list[Move] = field(default_factory=list)
    still_used_in: list[str] = field(default_factory=list)
    """IN_TRIGGER and so on: where a plug is still named."""


def settings_passed_on(can_dim: bool, can_fade: bool) -> frozenset[str]:
    """What an action may ask of a virtual switch besides on and off."""
    return (BRIGHTNESS_SETTINGS if can_dim else frozenset()) | (FADE_SETTINGS if can_fade else frozenset())


def point_at_switch(
    config: dict[str, Any], plugs: dict[str, str | None], switch: str, passes_on: frozenset[str] = frozenset()
) -> Moved:
    """plugs: {entity id: its id in the entity registry}, which actions picked by device use instead.
    passes_on: from settings_passed_on. An action with any other setting stays."""
    moved = Moved(deepcopy(config))
    names = every_name(plugs)
    change_steps(moved.config, names, Target(switch, passes_on), moved.moves)
    moved.still_used_in = places_naming(moved.config, set(names))
    return moved


def every_name(plugs: dict[str, str | None]) -> dict[str, str]:
    """{entity id or registry id: entity id}"""
    return {**{plug: plug for plug in plugs}, **{known_as: plug for plug, known_as in plugs.items() if known_as}}


# ── Switching a plug, or only reading it ──────────────────────────────────
def switches_a_plug(config: dict[str, Any], plugs: dict[str, str | None]) -> bool:
    """Whether an action does something to one of the plugs. Not when it's only in a trigger, a condition or
    a message. When in doubt, such as with a template, it counts."""
    named = pattern_of(every_name(plugs))
    return any(named.search(str(entities)) for step in every_step(config) for entities in entities_acted_on(step))


def checks(config: dict[str, Any], switch: dict[str, str | None]) -> bool:
    """Whether what it does can depend on the switch: named in a condition, a template or a blueprint's settings.
    Not when it only starts on it, or turns it on or off. Where the condition is doesn't matter, so one that
    comes too late, or guards something else, counts as well."""
    names = set(every_name(switch))
    return bool({IN_CONDITION, IN_BLUEPRINT} & set(places_naming(config, names))) or in_a_template(config, pattern_of(names))


def in_a_template(value: Any, named: re.Pattern[str]) -> bool:
    if isinstance(value, dict):
        return any(in_a_template(inside, named) for key, inside in value.items() if key not in ONLY_WORDS)
    if isinstance(value, list):
        return any(in_a_template(each, named) for each in value)
    return isinstance(value, str) and TEMPLATE in value and bool(named.search(value))


def every_step(holder: Any) -> Iterator[dict[str, Any]]:
    if isinstance(holder, list):
        for each in holder:
            yield from every_step(each)
    elif isinstance(holder, dict):
        yield holder
        for key, inside in holder.items():
            if key in STEPS_IN:
                yield from every_step(inside)


def entities_acted_on(step: dict[str, Any]) -> list[Any]:
    """What the step names as its target, if it's an action that can switch a plug."""
    action = next((step[key] for key in ACTION_KEYS if isinstance(step.get(key), str)), None)
    if action is None:
        return [step[ENTITY_ID]] if set(step) >= DEVICE_STEP and step[TYPE] in VERBS else []
    domain, _, verb = action.partition(".")
    if domain not in SWITCHABLE_PLUG_DOMAINS and verb not in VERBS and TEMPLATE not in action:
        return []  # e.g. notify, or homeassistant.update_entity
    parts = [step, *(step.get(key) for key in (TARGET, DATA, DATA_TEMPLATE))]
    return [part[ENTITY_ID] if isinstance(part, dict) else part for part in parts if isinstance(part, str) or (isinstance(part, dict) and ENTITY_ID in part)]


# ── Changing the actions ──────────────────────────────────────────────────
def change_steps(holder: Any, names: dict[str, str], switch: Target, moves: list[Move]) -> None:
    """Every step in here, and the steps inside those."""
    if isinstance(holder, list):
        for each in holder:
            change_steps(each, names, switch, moves)
    if not isinstance(holder, dict):
        return
    move = change_device_step(holder, names, switch) or change_action(holder, names, switch)
    if move:
        moves.append(move)
    for key, inside in holder.items():
        if key in STEPS_IN:
            change_steps(inside, names, switch, moves)


def change_device_step(step: dict[str, Any], names: dict[str, str], switch: Target) -> Move | None:
    """Picked by device in the editor: {"device_id": …, "domain": "switch", "type": "turn_on", "entity_id": …}."""
    plug = names.get(step[ENTITY_ID]) if isinstance(step.get(ENTITY_ID), str) else None
    known = DEVICE_STEP | {*KEPT_FROM_A_DEVICE_STEP, "metadata"}
    settings = {key: value for key, value in step.items() if key not in known}
    if plug is None or not set(step) >= DEVICE_STEP or step[TYPE] not in VERBS or not switch.takes(settings):
        return None
    verb = step[TYPE]
    kept = {key: step[key] for key in KEPT_FROM_A_DEVICE_STEP if key in step}
    step.clear()
    step.update({**kept, "action": f"{domain_of(switch.entity_id)}.{verb}", TARGET: {ENTITY_ID: switch.entity_id}})
    if settings:
        step[DATA] = dict(settings)
    return Move(verb, (plug,), settings)


def change_action(step: dict[str, Any], names: dict[str, str], switch: Target) -> Move | None:
    """{"action": "switch.turn_on", "target": {"entity_id": …}}, and the older ways to write it."""
    key = next((key for key in ACTION_KEYS if isinstance(step.get(key), str)), None)
    if key is None:
        return None
    verb = step[key].partition(".")[2]
    holder = holder_of_entities(step)
    settings = settings_of(step)
    if verb not in VERBS or holder is None or settings is None or not switch.takes(settings):
        return None
    now = as_list(holder[ENTITY_ID])
    plugs = tuple(names[each] for each in now if each in names)
    if not plugs:
        return None
    wanted = list(dict.fromkeys(switch.entity_id if each in names else each for each in now))
    action = f"{domain_for(step[key], wanted)}.{verb}"
    if action != step[key] and set(holder) & {DEVICE_ID, "area_id", "floor_id", "label_id"}:
        return None  # another domain would switch other things in that area too
    if settings and domain_of(action) != LIGHT:
        return None  # only light actions take a brightness
    step[key] = action
    holder[ENTITY_ID] = wanted if isinstance(holder[ENTITY_ID], list) or len(wanted) > 1 else wanted[0]
    return Move(verb, plugs, settings)


def holder_of_entities(step: dict[str, Any]) -> dict[str, Any] | None:
    """The part of the action that says which entities. None if it's in several places, or a template."""
    parts = [part for part in (step, step.get(TARGET), step.get(DATA)) if isinstance(part, dict) and ENTITY_ID in part]
    return parts[0] if len(parts) == 1 else None


def settings_of(step: dict[str, Any]) -> dict[str, Any] | None:
    """E.g. a brightness. None if they can't be read."""
    data = step.get(DATA) or {}
    if step.get(DATA_TEMPLATE) or not isinstance(data, dict):
        return None
    return {key: value for key, value in data.items() if key != ENTITY_ID}


def as_list(entities: Any) -> list[str]:
    """One, a list, or "switch.a, switch.b"."""
    if isinstance(entities, str):
        return [each.strip() for each in entities.split(",")]
    return [each for each in entities if isinstance(each, str)] if isinstance(entities, list) else []


def domain_of(entity_id: str) -> str:
    return entity_id.partition(".")[0]


def domain_for(action: str, entities: list[str]) -> str:
    """The plug may be a switch and the virtual switch a light."""
    domains = {domain_of(each) for each in entities}
    if domain_of(action) == ANY_DOMAIN or len(domains) > 1:
        return ANY_DOMAIN
    return domains.pop()


# ── What stays ────────────────────────────────────────────────────────────
def places_naming(config: dict[str, Any], names: set[str]) -> list[str]:
    named = pattern_of(names)
    found: dict[str, None] = {}

    def look(value: Any, place: str) -> None:
        if isinstance(value, dict):
            if place == IN_ACTION and isinstance(value.get("condition"), str):
                place = IN_CONDITION  # a condition between the actions
            for key, inside in value.items():
                if key not in ONLY_WORDS:
                    look(inside, PLACES.get(key, place) if place == IN_ACTION else place)
        elif isinstance(value, list):
            for each in value:
                look(each, place)
        elif isinstance(value, str) and named.search(value):
            found[place] = None

    look(config, IN_ACTION)
    return list(found)


def pattern_of(names: Iterable[str]) -> re.Pattern[str]:
    """Any of the names on its own, not as a part of a longer one."""
    return re.compile(rf"(?<!\w)(?:{'|'.join(map(re.escape, sorted(names)))})(?!\w)")
