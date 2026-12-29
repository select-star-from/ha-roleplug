"""Which power sensors belong to one outlet of a power strip.  (pure: no Home Assistant imports)

WHAT THIS DOES
    A strip can be one device with several outlets and a power sensor for each, perhaps with
    one more for the whole strip. Adding them all up for one outlet would count too much.
    An outlet and its sensor share a mark in their ids that the other outlets don't have, such
    as the "l1" in switch.strip_l1 and sensor.strip_l1_power. The integration's own ids are
    compared first, as they survive renaming, then the entity ids.
    If nothing tells the sensors apart, the answer is none, never a guess: they can be chosen by hand.
READS
    The outlets and power sensors on one device, as {entity id: the integration's own id}.
WRITES
    Nothing. Returns an answer.
"""

import re

SEPARATORS = re.compile(r"[^a-z0-9]+")
ONE = 1


def parts_of(some_id: str) -> set[str]:
    return set(SEPARATORS.split(some_id.lower())) - {""}


def marks_of(outlets: dict[str, str]) -> dict[str, set[str]]:
    """{outlet: the parts of its id that not every outlet has}"""
    parts = {outlet: parts_of(some_id) for outlet, some_id in outlets.items()}
    shared = set.intersection(*parts.values())
    return {outlet: own - shared for outlet, own in parts.items()}


def owner_of(sensor_id: str, marks: dict[str, set[str]]) -> str | None:
    """The outlet whose marks are all in the sensor's id. The one with most marks, so "1 usb" goes before "1"."""
    parts = parts_of(sensor_id)
    matching = [outlet for outlet, own in marks.items() if own and own <= parts]
    return max(matching, key=lambda outlet: len(marks[outlet]), default=None)


def sensors_of_outlet(outlet: str, outlets: dict[str, str], sensors: dict[str, str]) -> list[str]:
    """outlets: every outlet on the device, this one too."""
    if len(outlets) <= ONE:
        return list(sensors)
    by_own_id = (outlets, sensors)
    by_entity_id = ({each: each for each in outlets}, {each: each for each in sensors})
    for outlet_ids, sensor_ids in (by_own_id, by_entity_id):
        marks = marks_of(outlet_ids)
        owners = {sensor: owner_of(some_id, marks) for sensor, some_id in sensor_ids.items()}
        if not any(owners.values()):
            continue
        # The strip's main switch has no mark of its own, and neither has the strip's total.
        mine = outlet if marks[outlet] else None
        found = [sensor for sensor, owner in owners.items() if owner == mine]
        return found if mine or len(found) == ONE else []
    return list(sensors) if len(sensors) == ONE else []
