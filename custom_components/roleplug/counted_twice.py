"""Which devices in the Energy dashboard count the same energy.  (pure: no Home Assistant imports)

WHAT THIS DOES
    Given the dashboard's devices that have to do with RolePlug, finds the pairs that count the same
    energy without the dashboard knowing. It knows when one is the other's Upstream device, directly
    or through others in between. Three cases, each with its own way out:
        SET_UPSTREAM  a switch, and one it's in: the dashboard can be told.
        REMOVE_ONE    two switches that share a switch, or one whose Upstream device is taken already.
        PLUGS_OWN     a switch, and the energy sensor of its plug.
    Two switches that share a plug, such as Christmas Lights and Valentine's Lights, aren't a pair:
    only one is in service at a time. That's why what's counted is a sensor and the switch it's for.
    Each problem is said once, about the switches closest to it.
READS
    What each device counts, and the Upstream devices.
WRITES
    Nothing. Returns the pairs.
"""

from dataclasses import dataclass, field
from itertools import combinations
from typing import NamedTuple

SET_UPSTREAM = "set_upstream"
REMOVE_ONE = "remove_one"
PLUGS_OWN = "plugs_own"


@dataclass(frozen=True)
class Counter:
    """One device in the Energy dashboard."""

    statistic: str
    switch_id: str | None
    """None for a plug's own energy sensor."""
    counts: frozenset[tuple[str | None, str]]
    """(the switch it's for, the power sensor). A plug's own is for no switch."""
    holds: frozenset[str] = field(default_factory=frozenset)
    """The ids of the switches in it, at any depth."""

    @property
    def sensors(self) -> set[str]:
        return {sensor for _, sensor in self.counts}

    def contains(self, other: Counter) -> bool:
        """Not when each is in the other: then neither is the bigger one."""
        return other.switch_id in self.holds and self.switch_id not in other.holds


class CountedTwice(NamedTuple):
    """The smaller one first."""

    way_out: str
    first: Counter
    second: Counter


def find_counted_twice(counters: list[Counter], upstream_of: dict[str, str]) -> list[CountedTwice]:
    """upstream_of: {statistic: the statistic of its Upstream device}"""
    switches = [each for each in counters if each.switch_id]
    plugs = [each for each in counters if not each.switch_id]
    return [
        *switches_in_a_switch(switches, upstream_of),
        *switches_side_by_side(switches, upstream_of),
        *plugs_and_switches(plugs, switches, upstream_of),
    ]


def switches_in_a_switch(switches: list[Counter], upstream_of: dict[str, str]) -> list[CountedTwice]:
    found = []
    for one in switches:
        around = [other for other in switches if other.contains(one) and other.counts & one.counts]
        if around and not any(dashboard_knows(one, other, upstream_of) for other in around):
            way_out = REMOVE_ONE if one.statistic in upstream_of else SET_UPSTREAM
            found.append(CountedTwice(way_out, one, smallest(around)))
    return found


def switches_side_by_side(switches: list[Counter], upstream_of: dict[str, str]) -> list[CountedTwice]:
    """Neither is in the other, but they share a switch."""
    return [
        CountedTwice(REMOVE_ONE, one, other)
        for one, other in combinations(switches, 2)
        if one.counts & other.counts
        and not one.contains(other)
        and not other.contains(one)
        and not dashboard_knows(one, other, upstream_of)
    ]


def plugs_and_switches(
    plugs: list[Counter], switches: list[Counter], upstream_of: dict[str, str]
) -> list[CountedTwice]:
    found = []
    for plug in plugs:
        using = [each for each in switches if each.sensors & plug.sensors]
        for one in using:
            if any(one.contains(other) for other in using):
                continue  # said about the switch in it
            itself_or_around = [each for each in using if each is one or each.contains(one)]
            if not any(dashboard_knows(plug, each, upstream_of) for each in itself_or_around):
                found.append(CountedTwice(PLUGS_OWN, one, plug))
    return found


def dashboard_knows(one: Counter, other: Counter, upstream_of: dict[str, str]) -> bool:
    """That one of them includes the other."""
    return one.statistic in everything_upstream(other.statistic, upstream_of) or (
        other.statistic in everything_upstream(one.statistic, upstream_of)
    )


def everything_upstream(statistic: str, upstream_of: dict[str, str]) -> set[str]:
    found: set[str] = set()
    while (upstream := upstream_of.get(statistic)) and upstream not in found:
        found.add(upstream)
        statistic = upstream
    return found


def smallest(counters: list[Counter]) -> Counter:
    return min(counters, key=lambda each: len(each.counts))
