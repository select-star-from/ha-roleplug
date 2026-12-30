"""Turn plugs on or off.

WHAT THIS DOES
    plan_plug_commands (pure): groups the plugs by their kind (switch, light, fan…)
    and picks each kind's own turn_on / turn_off service. Brightness and fades go only to
    lights; Home Assistant leaves them out for a light that can't dim or fade.
    send_plug_commands: asks Home Assistant to carry the plan out.
READS
    The list of online plugs (from switch_state.plugs_that_can_be_switched), and how bright.
WRITES
    Service calls to Home Assistant.

This file imports nothing from Home Assistant: the running Home Assistant is
handed in, so the planning part can be tested on its own.
"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant

TURN_ON = "turn_on"
TURN_OFF = "turn_off"
ENTITY_ID = "entity_id"
LIGHT = "light"


@dataclass
class PlugCommand:
    """One service call: e.g. light.turn_on for these lights."""

    domain: str
    service: str
    plugs: list[str]
    extra: dict[str, Any] = field(default_factory=dict)
    """For lights: brightness and transition (how many seconds to fade)."""


def kind_of_plug(plug: str) -> str:
    """The part of the entity id before the dot: "switch.porch_plug" -> "switch"."""
    return plug.split(".", 1)[0]


def plan_plug_commands(plugs: list[str], turn_on: bool, for_lights: dict[str, Any] | None = None) -> list[PlugCommand]:
    """One command per kind of plug, kinds in alphabetical order, plugs in the order given."""
    service = TURN_ON if turn_on else TURN_OFF
    plugs_by_kind: dict[str, list[str]] = {}
    for plug in plugs:
        plugs_by_kind.setdefault(kind_of_plug(plug), []).append(plug)
    return [
        PlugCommand(kind, service, plugs_by_kind[kind], dict(for_lights or {}) if kind == LIGHT else {})
        for kind in sorted(plugs_by_kind)
    ]


async def send_plug_commands(
    hass: HomeAssistant, plugs: list[str], turn_on: bool, for_lights: dict[str, Any] | None = None
) -> None:
    """Switch every given plug, every kind at the same time, and wait until Home Assistant has
    handled them all. If one kind fails, the others still go through; then the problem is reported."""
    results = await asyncio.gather(
        *(
            hass.services.async_call(
                command.domain, command.service, {ENTITY_ID: command.plugs, **command.extra}, blocking=True
            )
            for command in plan_plug_commands(plugs, turn_on, for_lights)
        ),
        return_exceptions=True,
    )
    for result in results:
        if isinstance(result, BaseException):
            raise result
