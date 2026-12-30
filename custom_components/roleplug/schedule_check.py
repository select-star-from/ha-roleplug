"""Make an automation or script check a virtual switch's Automatic schedule.  (pure: no Home Assistant imports)

WHAT THIS DOES
    Takes an automation as Home Assistant's editor saves it, and returns a copy that switches the virtual
    switch only while its Automatic schedule is on. Where the check goes depends on what else it does:
        ONLY_THE_ACTION   one action switches it, among others: only that action gets the check
        EVERYTHING        it starts with switching it: the check goes before all of it
        FROM_THERE        something else comes first: the check goes just before it switches the virtual switch
    The last two check once and cover the rest. Separate checks could turn a pump on, and then skip turning
    it off because the schedule was turned off in between.
    Also lists what else is skipped while the schedule is off, to say so first.
READS
    The automation or script passed in. It isn't changed.
WRITES
    Nothing. Returns the copy.
"""

from copy import deepcopy
from dataclasses import dataclass, field
from typing import Any

from .move_automations import (
    ACTION_KEYS,
    DEVICE_STEP,
    TEMPLATE,
    as_list,
    checks,
    entities_acted_on,
    every_name,
    every_step,
    pattern_of,
    switches_a_plug,
)

EVERYTHING, ONLY_THE_ACTION, FROM_THERE = "everything", "only_the_action", "from_there"
FROM_A_BLUEPRINT, ALREADY_CHECKS, NOT_FOUND = "blueprint", "already_checks", "not_found"
"""Why the check can't be added."""

AUTOMATION_STEPS = ("actions", "action")
"""New and old name for the same thing, as with the conditions."""
SCRIPT_STEPS = "sequence"
CONDITIONS = ("conditions", "condition")
BLUEPRINT = "use_blueprint"
OTHER_THINGS_IT_DOES = ("scene", "event")


@dataclass
class CheckAdded:
    config: dict[str, Any]
    waits: str | None = None
    """EVERYTHING and so on. None if it can't be added."""
    why_not: str | None = None
    also: list[str] = field(default_factory=list)
    """What else is skipped: entity ids or their registry ids, or an action such as notify.phone."""


def add_check(config: dict[str, Any], switch: dict[str, str | None], schedule: dict[str, str | None]) -> CheckAdded:
    """switch, schedule: {entity id: its id in the entity registry}"""
    if BLUEPRINT in config:
        return CheckAdded(config, why_not=FROM_A_BLUEPRINT)
    if checks(config, schedule):
        return CheckAdded(config, why_not=ALREADY_CHECKS)
    config = deepcopy(config)
    key = next((key for key in (*AUTOMATION_STEPS, SCRIPT_STEPS) if key in config), AUTOMATION_STEPS[0])
    steps = listed(config.get(key))
    switching = [place for place, step in enumerate(steps) if isinstance(step, dict) and switches_a_plug(step, switch)]
    if not switching:
        return CheckAdded(config, why_not=NOT_FOUND)

    [entity_id] = schedule
    check = {"condition": "state", "entity_id": entity_id, "state": "on"}
    first = switching[0]
    if len(steps) > 1 and len(switching) == 1 and is_one_action(steps[first]):
        skipped = [steps[first]]
        config[key] = [*steps[:first], {"if": [check], "then": skipped}, *steps[first + 1:]]
        return CheckAdded(config, ONLY_THE_ACTION, also=other_things(skipped, switch))
    skipped = steps[first:]
    if first == 0 and key in AUTOMATION_STEPS:
        conditions = next((key for key in CONDITIONS if key in config), CONDITIONS[0])
        config[conditions] = [*listed(config.get(conditions)), check]
    else:
        config[key] = [*steps[:first], check, *skipped]
    return CheckAdded(config, FROM_THERE if first else EVERYTHING, also=other_things(skipped, switch))


def listed(value: Any) -> list[Any]:
    """One is allowed without a list around it."""
    if isinstance(value, list):
        return value
    return [value] if value else []


def is_one_action(step: dict[str, Any]) -> bool:
    """Not a choose or a repeat, with more steps inside."""
    return bool(entities_acted_on(step))


def other_things(steps: list[Any], switch: dict[str, str | None]) -> list[str]:
    ours = pattern_of(every_name(switch))
    found: dict[str, None] = {}
    for step in every_step(steps):
        for thing in things_done(step):
            if not ours.fullmatch(thing):
                found[thing] = None
    return list(found)


def things_done(step: dict[str, Any]) -> list[str]:
    """The entities it acts on, or else the action."""
    if set(step) >= DEVICE_STEP:
        return [] if "condition" in step else as_list(step["entity_id"])
    action = next((step[key] for key in ACTION_KEYS if isinstance(step.get(key), str)), None)
    if action is None:
        return [step[key] for key in OTHER_THINGS_IT_DOES if isinstance(step.get(key), str)]
    parts = [step, step.get("target"), step.get("data")]
    entities = [each for part in parts if isinstance(part, dict) for each in as_list(part.get("entity_id"))]
    return entities if entities and not any(TEMPLATE in each for each in entities) else [action]
