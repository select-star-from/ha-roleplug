"""Follow plugs (and power sensors) as their state changes.

WHAT THIS DOES
    Reads an entity's state now, and calls you back whenever it changes.
    "Offline" comes through as a change too ("unavailable"), so nothing is missed.
READS
    Home Assistant's state machine.
WRITES
    Nothing. Calls the function it is given.
"""

from collections.abc import Callable
from typing import Final

from homeassistant.core import Event, EventStateChangedData, HomeAssistant, callback
from homeassistant.helpers.event import async_track_state_change_event

WhenStateChanges = Callable[[str, str | None], None]
"""Called with (entity id, new state text, or None if the entity was removed)."""

ENTITY_ID: Final = "entity_id"
NEW_STATE: Final = "new_state"


def read_state_now(hass: HomeAssistant, entity_id: str) -> str | None:
    """The entity's current state text, or None if Home Assistant doesn't know it yet."""
    state = hass.states.get(entity_id)
    return state.state if state else None


def follow_state_changes(
    hass: HomeAssistant, entity_ids: list[str], when_state_changes: WhenStateChanges
) -> Callable[[], None]:
    """Start following. Returns a function that stops following."""

    @callback
    def state_changed(event: Event[EventStateChangedData]) -> None:
        new_state = event.data[NEW_STATE]
        when_state_changes(event.data[ENTITY_ID], new_state.state if new_state else None)

    return async_track_state_change_event(hass, entity_ids, state_changed)
