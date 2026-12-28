"""Virtual switches assigned to virtual switches: who contains whom.  (pure: no Home Assistant imports)

WHAT THIS DOES
    everything_inside / groups_above / chains_above: down and up from one switch, at any depth.
    would_loop: whether assigning one switch to another makes a switch contain itself.
    find_repeated_plug / plug_repeated_by_adding / plugs_already_in: a plug that's in a group
        and also in a switch inside that group. Two switches side by side in a group may share
        a plug, such as Christmas Lights and Valentine's Lights.
    Neither does harm (look_inside.py switches each plug once), but both are confusing to look
    at, so RolePlug's own lists keep them out.
READS
    The saved switches, as a tree: {switch id: SavedSwitch}.
WRITES
    Nothing. Returns answers.
"""

from collections.abc import Callable
from dataclasses import dataclass

Tree = dict[str, "SavedSwitch"]
RepeatedPlug = tuple[str, str, str]
"""(plug, id of the outer switch it's in, id of the switch inside that one it's also in)"""


@dataclass(frozen=True)
class SavedSwitch:
    switch_id: str
    name: str
    plugs: list[str]
    """As assigned. A Home Assistant group isn't looked inside: plugs repeated through one are allowed."""
    virtual_switches: list[str]
    """Ids of the switches assigned to it. One that was deleted may still be listed."""


def switches_in(tree: Tree, switch_id: str) -> list[str]:
    """Assigned directly to it, without any that were deleted."""
    return [inside for inside in tree[switch_id].virtual_switches if inside in tree]


def groups_of(tree: Tree, switch_id: str) -> list[str]:
    """The switches it's assigned to directly."""
    return [other.switch_id for other in tree.values() if switch_id in other.virtual_switches]


def everyone_reached(start: str, next_ones: Callable[[str], list[str]]) -> list[str]:
    """Each one once, nearest branch first. The start itself is only in it if there's a loop."""
    reached: list[str] = []
    still_to_visit = list(reversed(next_ones(start)))
    while still_to_visit:
        switch_id = still_to_visit.pop()
        if switch_id not in reached:
            reached.append(switch_id)
            still_to_visit.extend(reversed(next_ones(switch_id)))
    return reached


def everything_inside(tree: Tree, switch_id: str) -> list[str]:
    return everyone_reached(switch_id, lambda each: switches_in(tree, each))


def groups_above(tree: Tree, switch_id: str) -> list[str]:
    return everyone_reached(switch_id, lambda each: groups_of(tree, each))


def chains_above(tree: Tree, switch_id: str) -> list[list[str]]:
    """Every way down to it, from the top: [["christmas", "outdoor"], ["downstairs"]]."""

    def chains_to(current: str, already_in_chain: list[str]) -> list[list[str]]:
        groups = [group for group in groups_of(tree, current) if group not in already_in_chain]
        if not groups:
            return [[]]
        return [[*chain, group] for group in groups for chain in chains_to(group, [*already_in_chain, group])]

    return [chain for chain in chains_to(switch_id, [switch_id]) if chain]


def would_loop(tree: Tree, switch_id: str, assigned: str) -> bool:
    return assigned == switch_id or switch_id in everything_inside(tree, assigned)


def first_repeat(tree: Tree, outer_ones: list[str], inner_ones: list[str]) -> RepeatedPlug | None:
    for outer in outer_ones:
        for inner in inner_ones:
            for plug in tree[outer].plugs:
                if outer != inner and plug in tree[inner].plugs:
                    return plug, outer, inner
    return None


def find_repeated_plug(tree: Tree, switch_id: str) -> RepeatedPlug | None:
    """Between this switch and what's inside it, or between either of those and a group above."""
    above = groups_above(tree, switch_id)
    inside = everything_inside(tree, switch_id)
    return first_repeat(tree, [switch_id], inside) or first_repeat(tree, above, [switch_id, *inside])


def plug_repeated_by_adding(tree: Tree, switch_id: str, added: str) -> RepeatedPlug | None:
    """What find_repeated_plug would find because of the added switch alone."""
    return first_repeat(tree, [switch_id, *groups_above(tree, switch_id)], [added, *everything_inside(tree, added)])


def plugs_already_in(tree: Tree, switch_id: str) -> dict[str, str]:
    """{plug: id of the switch it's in}, for every plug this switch would repeat."""
    found: dict[str, str] = {}
    for other in [*everything_inside(tree, switch_id), *groups_above(tree, switch_id)]:
        if other != switch_id:
            for plug in tree[other].plugs:
                found.setdefault(plug, other)
    return found
