"""Switch entities: the virtual switch itself (when shown as a switch),
"In service" and "Automatic schedule".

WHAT THIS DOES
    Declares the entities; the decisions are made in switch_state.py, virtual_switch.py and
    saved_schedules.py.
    "In service" and "Automatic schedule" remember their last state across restarts. Both are
    settings to Home Assistant (config), so "turn off everything in the living room" leaves them alone.
"""

from typing import Any

from homeassistant.components.switch import SwitchEntity
from homeassistant.const import STATE_OFF, STATE_ON, EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.restore_state import RestoreEntity

from . import RolePlugEntry
from .device_contents import (
    AUTOMATIC_SCHEDULE,
    IN_SERVICE,
    THE_SWITCH,
    entities_this_switch_needs,
)
from .entity import TheSwitchItself, VirtualSwitchEntity, add_entities_for_each_switch
from .other_virtual_switches import running_switches
from .saved_schedules import saved_schedules
from .switch_state import SwitchState
from .virtual_switch import VirtualSwitch

PARALLEL_UPDATES = 0
"""No limit: with one, a switch inside another could end up waiting for itself."""

THIS_PLATFORM = "switch"
PAUSED_BY = "paused_by"
RUNNING_ALTHOUGH_PAUSED = "running_although_paused"
RUNNING_ON_THEIR_OWN = "running_on_their_own"
PAUSES_ITS_SWITCHES = "pauses_its_switches"


async def async_setup_entry(
    hass: HomeAssistant,
    entry: RolePlugEntry,
    add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    add_entities_for_each_switch(entry, add_entities, switch_entities_for)


def switch_entities_for(virtual_switch: VirtualSwitch) -> list[SwitchEntity]:
    """Whichever switch entities this virtual switch needs."""
    needed = entities_this_switch_needs(virtual_switch.settings)
    entities = []
    if needed.get(THE_SWITCH) == THIS_PLATFORM:
        entities.append(TheVirtualSwitch(virtual_switch))
    if IN_SERVICE in needed:
        entities.append(InServiceSwitch(virtual_switch))
    if AUTOMATIC_SCHEDULE in needed:
        entities.append(AutomaticScheduleSwitch(virtual_switch))
    return entities


class TheVirtualSwitch(TheSwitchItself, SwitchEntity):
    """The switch automations and dashboards use. Its name is the device's name."""

    def __init__(self, virtual_switch: VirtualSwitch) -> None:
        super().__init__(virtual_switch, THE_SWITCH)

    @property
    def available(self) -> bool:
        return self.virtual_switch.state is not SwitchState.UNAVAILABLE

    @property
    def is_on(self) -> bool:
        return self.virtual_switch.state is SwitchState.ON

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Which plugs are behind it and how each one is, for dashboards and debugging."""
        return {"plugs": self.virtual_switch.plug_states}

    async def async_turn_on(self, **kwargs: Any) -> None:
        await self.virtual_switch.turn_on()

    async def async_turn_off(self, **kwargs: Any) -> None:
        await self.virtual_switch.turn_off()


class RememberedSwitch(VirtualSwitchEntity, SwitchEntity, RestoreEntity):
    """A setting-like switch that comes back after a restart the way it was left. Starts on."""

    _started = False

    def _tell_virtual_switch(self, on: bool) -> None:
        raise NotImplementedError

    def _read_from_virtual_switch(self) -> bool:
        raise NotImplementedError

    def _restore(self, was_on: bool) -> None:
        self._tell_virtual_switch(was_on)

    def _start_fresh(self) -> None:
        """Nothing to restore: a brand-new switch. Keep the starting value."""

    @property
    def is_on(self) -> bool:
        return self._read_from_virtual_switch()

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        # A new entity id adds it again while it's running. Home Assistant remembers nothing under
        # the new id, so it would count as brand new; what it is now is right.
        if self._started:
            return
        self._started = True
        last_state = await self.async_get_last_state()
        if last_state is not None and last_state.state in (STATE_ON, STATE_OFF):
            self._restore(last_state.state == STATE_ON)
        else:
            self._start_fresh()

    async def async_turn_on(self, **kwargs: Any) -> None:
        self._tell_virtual_switch(True)

    async def async_turn_off(self, **kwargs: Any) -> None:
        self._tell_virtual_switch(False)


class InServiceSwitch(RememberedSwitch):
    """Off: the virtual switch shows unavailable but still exists, so nothing that uses it breaks.
    Turning it on is refused while another switch sharing a plug is in service (virtual_switch.py)."""

    _attr_entity_category = EntityCategory.CONFIG

    def __init__(self, virtual_switch: VirtualSwitch) -> None:
        super().__init__(virtual_switch, IN_SERVICE)

    def _tell_virtual_switch(self, on: bool) -> None:
        self.virtual_switch.set_in_service(on)

    def _read_from_virtual_switch(self) -> bool:
        return self.virtual_switch.in_service

    def _restore(self, was_on: bool) -> None:
        self.virtual_switch.restore_in_service(was_on)

    def _start_fresh(self) -> None:
        self.virtual_switch.start_in_service_if_free()


class AutomaticScheduleSwitch(VirtualSwitchEntity, SwitchEntity, RestoreEntity):
    """Schedules (automations, scripts, Node-RED flows) check this before switching. Off pauses them without
    editing them. Also off while a group it's in is paused. Remembered in saved_schedules.py."""

    _attr_entity_category = EntityCategory.CONFIG

    def __init__(self, virtual_switch: VirtualSwitch) -> None:
        super().__init__(virtual_switch, AUTOMATIC_SCHEDULE)

    @property
    def is_on(self) -> bool:
        return self.virtual_switch.automatic_schedule_on

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Why it's on or off, for the page and for dashboards. Groups and switches by name."""
        switch_id = self.virtual_switch.switch_id
        now = saved_schedules(self.hass).now
        return {
            PAUSED_BY: self._names(now.paused_by[switch_id]),
            RUNNING_ALTHOUGH_PAUSED: self._names(now.running_although_paused(switch_id)),
            RUNNING_ON_THEIR_OWN: self._names(now.running_on_their_own(switch_id)),
            PAUSES_ITS_SWITCHES: now.schedules[switch_id].pause_switches is not False,
        }

    def _names(self, switch_ids: list[str]) -> list[str]:
        running = running_switches(self.hass)
        return [running[switch_id].name for switch_id in switch_ids if switch_id in running]

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        last_state = await self.async_get_last_state()
        was_on = last_state is None or last_state.state != STATE_OFF
        await saved_schedules(self.hass).restore(self.virtual_switch.switch_id, was_on)

    async def async_turn_on(self, **kwargs: Any) -> None:
        await saved_schedules(self.hass).turn_on(self.virtual_switch.switch_id)

    async def async_turn_off(self, **kwargs: Any) -> None:
        await saved_schedules(self.hass).turn_off(self.virtual_switch.switch_id)
