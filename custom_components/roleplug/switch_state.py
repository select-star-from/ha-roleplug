"""Work out the virtual switch's state from its plugs.  (pure: no Home Assistant imports)

WHAT THIS DOES
    Given the state of every plug, the "shows on when" choice and whether the
    switch is in service, decides: on, off or unavailable.
    Offline plugs are left out instead of holding everything up.
READS
    Plug states as text, exactly as Home Assistant reports them ("on", "off",
    "unavailable", "unknown"), or None for a plug that hasn't reported yet.
WRITES
    Nothing. Returns an answer.
"""

from enum import Enum

from .settings_keys import SHOWS_ON_WHEN_ALL_PLUGS_ARE_ON

PLUG_IS_ON = "on"
PLUG_IS_OFF = "off"
ONLINE_PLUG_STATES = {PLUG_IS_ON, PLUG_IS_OFF}
"""Anything else ("unavailable", "unknown", nothing yet) means the plug is offline."""
GONE = {None, "unavailable"}
"""The plug can't be reached, or isn't in Home Assistant."""


class SwitchState(Enum):
    """What the virtual switch shows in Home Assistant."""

    ON = "on"
    OFF = "off"
    UNAVAILABLE = "unavailable"


def plug_is_online(plug_state: str | None) -> bool:
    """True when the plug reports a real on or off."""
    return plug_state in ONLINE_PLUG_STATES


def plugs_that_can_be_switched(plug_states: dict[str, str | None]) -> list[str]:
    """The plugs that are online, in the order they were chosen. Offline plugs are skipped."""
    return [plug for plug, state in plug_states.items() if plug_is_online(state)]


def plugs_that_dropped_out(plug_states: dict[str, str | None]) -> list[str]:
    """Not "unknown": some plugs say that until they're first switched, and nothing is wrong with them."""
    return [plug for plug, state in plug_states.items() if state in GONE]


def every_plug_is_offline(plug_states: dict[str, str | None]) -> bool:
    """False with no plugs at all: then there's nothing to be offline."""
    return bool(plug_states) and not plugs_that_can_be_switched(plug_states)


def plugs_on_and_off(plug_states: dict[str, str | None], in_service: bool) -> tuple[list[str], list[str]]:
    """(on, off), of the online plugs. With some in both, the switch is partly on. Out of service: none."""
    online = plugs_that_can_be_switched(plug_states) if in_service else []
    on = [plug for plug in online if plug_states[plug] == PLUG_IS_ON]
    return on, [plug for plug in online if plug not in on]


def work_out_switch_state(
    plug_states: dict[str, str | None],
    shows_on_when: str,
    in_service: bool,
) -> SwitchState:
    """Decide on, off or unavailable.

    1. Out of service: unavailable. The switch still exists, so automations that
       use it don't break; they just can't switch anything.
    2. No plug online: unavailable. We don't pretend to know.
    3. Otherwise look only at the online plugs:
       "any" -> on if at least one is on;  "all" -> on only if every one is on.
    """
    if not in_service:
        return SwitchState.UNAVAILABLE

    online_states = [state for state in plug_states.values() if plug_is_online(state)]
    if not online_states:
        return SwitchState.UNAVAILABLE

    if shows_on_when == SHOWS_ON_WHEN_ALL_PLUGS_ARE_ON:
        switch_is_on = all(state == PLUG_IS_ON for state in online_states)
    else:
        switch_is_on = any(state == PLUG_IS_ON for state in online_states)

    return SwitchState.ON if switch_is_on else SwitchState.OFF
