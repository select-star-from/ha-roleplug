"""Find the real plugs behind what's assigned to a switch.  (pure: no Home Assistant imports)

WHAT THIS DOES
    What's assigned may be a real plug, or something with plugs inside it: a group, a
    group of groups, a virtual switch in a group. This replaces each of those with what's
    inside it until only real plugs are left, each one once. Nothing is looked inside
    twice, so a loop (a group that contains itself, however far down) simply ends.
READS
    The assigned entity ids, and a function that says what's inside one of them.
WRITES
    Nothing. Returns an answer.
"""

from collections.abc import Callable
from dataclasses import dataclass

InsideOf = Callable[[str], list[str] | None]
"""Given an entity id: the entity ids inside it, or None if it's a real plug."""


@dataclass(frozen=True)
class Found:
    real_plugs: list[str]
    """Each real plug once, in the order they were found."""
    looked_inside: list[str]
    """Every group (or virtual switch) on the way there, each once."""


def look_inside(assigned: list[str], inside_of: InsideOf) -> Found:
    real_plugs: list[str] = []
    looked_inside: list[str] = []
    seen: set[str] = set()
    still_to_look_at = list(reversed(assigned))
    while still_to_look_at:
        entity_id = still_to_look_at.pop()
        if entity_id in seen:
            continue
        seen.add(entity_id)
        inside = inside_of(entity_id)
        if inside is None:
            real_plugs.append(entity_id)
        else:
            looked_inside.append(entity_id)
            still_to_look_at.extend(reversed(inside))
    return Found(real_plugs, looked_inside)
