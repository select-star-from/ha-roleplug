"""Stop a command that comes back round to the switch it started from.  (pure: no Home Assistant imports)

WHAT THIS DOES
    The backup for loops look_inside.py can't see, such as a custom switch that turns this
    one on. While a switch is carrying out "on", another "on" that arrives because of it is
    stopped. "Off" isn't, and neither is an "on" that arrives later: those are new commands.
    A command carries its history with it (Python's context variables do that, also through
    Home Assistant's own actions), so commands from anywhere else are never mistaken for it.
READS
    Which switch, and on or off.
WRITES
    Nothing outside this file.
"""

from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass


@dataclass
class Command:
    switch_id: str
    turn_on: bool
    in_progress: bool = True
    """Something set off by a command keeps its history even after the command is done, so it's marked."""


_commands_that_led_here: ContextVar[tuple[Command, ...]] = ContextVar("roleplug_commands", default=())


@contextmanager
def first_time_round(switch_id: str, turn_on: bool) -> Iterator[bool]:
    """Wrap carrying out a command in this. False means it came back round: do nothing."""
    led_here = _commands_that_led_here.get()
    if any(c.in_progress and (c.switch_id, c.turn_on) == (switch_id, turn_on) for c in led_here):
        yield False
        return
    command = Command(switch_id, turn_on)
    before = _commands_that_led_here.set((*led_here, command))
    try:
        yield True
    finally:
        command.in_progress = False
        _commands_that_led_here.reset(before)
