"""Which virtual switches and plugs can be assigned to a virtual switch, and why not.

WHAT THIS DOES
    Fills in switch_tree.py's questions from the saved switches, plus the answers being given
    on the page or in a form but not saved yet (the draft).
    assign_choices: what the page grays out, and the words to show beside it.
    switches_that_fit: the same for the forms, which can't gray out a choice.
    check_tree: the same rules again when saving, in case something changed meanwhile.
READS
    The saved switches and the plugs' names.
WRITES
    Nothing.
"""

from dataclasses import dataclass
from typing import Any

from homeassistant.core import HomeAssistant

from .device_contents import THE_SWITCH, platform_of_the_switch
from .other_virtual_switches import entity_id_of, name_of, saved_switches
from .plug_choices import name_of_plug
from .settings_keys import ICON, PLUGS, SHOW_AS, SHOW_AS_SWITCH, VIRTUAL_SWITCHES
from .setup_checks import PLUG_ALREADY_IN_GROUP, SWITCH_WOULD_LOOP
from .switch_tree import (
    SavedSwitch,
    Tree,
    chains_above,
    find_repeated_plug,
    plug_repeated_by_adding,
    plugs_already_in,
    would_loop,
)

NEW_SWITCH = "new"
"""Stands for the switch being added, which has no id yet."""


@dataclass(frozen=True)
class TreeProblem:
    field: str
    problem: str
    words: dict[str, str]
    """What to fill in in the problem's text."""


def saved_tree(hass: HomeAssistant) -> Tree:
    return {
        saved.subentry_id: SavedSwitch(
            saved.subentry_id, name_of(saved), list(saved.data.get(PLUGS, [])), list(saved.data.get(VIRTUAL_SWITCHES, []))
        )
        for saved in saved_switches(hass)
    }


def tree_with_draft(
    hass: HomeAssistant, switch_id: str | None, plugs: list[str], virtual_switches: list[str], name: str = ""
) -> tuple[Tree, str]:
    """The saved switches with this one as it's about to be. Returns (tree, its id in the tree)."""
    tree = saved_tree(hass)
    my_id = switch_id or NEW_SWITCH
    my_name = name or (tree[my_id].name if my_id in tree else "")
    tree[my_id] = SavedSwitch(my_id, my_name, plugs, virtual_switches)
    return tree, my_id


def only_existing(hass: HomeAssistant, switch_ids: list[str]) -> list[str]:
    """Without any deleted meanwhile, and each once."""
    exist = {saved.subentry_id for saved in saved_switches(hass)}
    return [switch_id for switch_id in dict.fromkeys(switch_ids) if switch_id in exist]


def assign_choices(
    hass: HomeAssistant, switch_id: str | None, plugs: list[str], virtual_switches: list[str]
) -> dict[str, Any]:
    tree, my_id = tree_with_draft(hass, switch_id, plugs, virtual_switches)

    def repeat_of(candidate: str) -> dict[str, str | None] | None:
        repeat = plug_repeated_by_adding(tree, my_id, candidate)
        if repeat is None:
            return None
        plug, outer, _inner = repeat
        return {"plug": name_of_plug(hass, plug), "already_in": tree[outer].name or None}

    offered = [
        {
            "id": saved.subentry_id,
            "name": name_of(saved),
            "entity_id": entity_id_of(hass, saved.subentry_id, THE_SWITCH, platform_of_the_switch(saved.data)),
            "icon": saved.data.get(ICON),
            "show_as": saved.data.get(SHOW_AS, SHOW_AS_SWITCH),
            "would_loop": would_loop(tree, my_id, saved.subentry_id),
            "repeats_plug": repeat_of(saved.subentry_id),
        }
        for saved in saved_switches(hass)
        if saved.subentry_id != my_id
    ]
    return {
        "virtual_switches": sorted(offered, key=lambda each: each["name"].casefold()),
        "plugs_already_in": {plug: tree[other].name for plug, other in plugs_already_in(tree, my_id).items()},
    }


def switches_that_fit(hass: HomeAssistant, switch_id: str, plugs: list[str], keep: list[str]) -> dict[str, str]:
    """{switch id: name}. keep: the ones it has already, which must stay on offer."""
    return {
        each["id"]: each["name"]
        for each in assign_choices(hass, switch_id, plugs, keep)["virtual_switches"]
        if each["id"] in keep or not (each["would_loop"] or each["repeats_plug"])
    }


def check_tree(
    hass: HomeAssistant, switch_id: str | None, name: str, plugs: list[str], virtual_switches: list[str]
) -> TreeProblem | None:
    tree, my_id = tree_with_draft(hass, switch_id, plugs, virtual_switches, name)
    for assigned in virtual_switches:
        if would_loop(tree, my_id, assigned):
            return TreeProblem(VIRTUAL_SWITCHES, SWITCH_WOULD_LOOP, {"other": tree[assigned].name, "name": name})
    repeat = find_repeated_plug(tree, my_id)
    if repeat is None:
        return None
    plug, outer, inner = repeat
    other = inner if outer == my_id else outer
    # Beside the plugs if they were changed too: that's where it's easiest to undo.
    saved_plugs = saved_tree(hass)[my_id].plugs if switch_id else None
    field = VIRTUAL_SWITCHES if saved_plugs is not None and set(saved_plugs) == set(plugs) else PLUGS
    return TreeProblem(field, PLUG_ALREADY_IN_GROUP, {"plug": name_of_plug(hass, plug), "other": tree[other].name, "name": name})


def describe_chains_above(hass: HomeAssistant, switch_id: str) -> list[list[dict[str, str]]]:
    tree = saved_tree(hass)
    return [[{"id": each, "name": tree[each].name} for each in chain] for chain in chains_above(tree, switch_id)]
