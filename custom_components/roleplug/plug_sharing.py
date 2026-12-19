"""Plugs shared by several virtual switches.  (pure: no Home Assistant imports)

WHAT THIS DOES
    A plug may belong to several virtual switches, e.g. permanent LEDs used by
    "Christmas Lights" in December and "Valentine's Lights" in February.
    The one rule: at most one switch that uses a plug is in service at a time,
    so two switches never fight over the same plug.
    These functions answer: who shares my plugs? who is blocking me? who must
    step aside when I'm put in service? should a new switch start in service?
READS
    This switch's plugs, and a summary of every other virtual switch.
WRITES
    Nothing. Returns answers.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class OtherSwitch:
    """What this file needs to know about another virtual switch."""

    switch_id: str
    name: str
    plugs: list[str]
    in_service: bool


def shares_a_plug_with(my_plugs: list[str], other: OtherSwitch) -> bool:
    return any(plug in other.plugs for plug in my_plugs)


def switches_sharing_plugs(my_plugs: list[str], others: list[OtherSwitch]) -> list[OtherSwitch]:
    """Every other switch that uses at least one of my plugs, in or out of service."""
    return [other for other in others if shares_a_plug_with(my_plugs, other)]


def find_switch_holding_a_shared_plug(
    my_plugs: list[str], others: list[OtherSwitch]
) -> tuple[str, OtherSwitch] | None:
    """The first in-service switch using one of my plugs, with that plug; None if nobody is in the way."""
    for plug in my_plugs:
        for other in others:
            if other.in_service and plug in other.plugs:
                return plug, other
    return None


def switches_to_take_out_of_service(
    my_plugs: list[str], others: list[OtherSwitch]
) -> list[OtherSwitch]:
    """Who must step aside when I'm put in service: every in-service switch sharing a plug with me."""
    return [other for other in switches_sharing_plugs(my_plugs, others) if other.in_service]


def should_start_in_service(my_plugs: list[str], others: list[OtherSwitch]) -> bool:
    """A brand-new switch starts in service, unless another switch already has one of its plugs in service.
    That way creating a switch can never break the one-in-service rule."""
    return find_switch_holding_a_shared_plug(my_plugs, others) is None
