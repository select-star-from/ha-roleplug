"""Binary sensor entities: "Running", when power monitoring is on, "Partly on" and "Plug offline".

WHAT THIS DOES
    Shows whether the appliance is running, by the rule in power_monitoring.py.
    Partly on: some of the plugs are on and some are off. For a dashboard or an
    automation: turning the switch on then brings on the rest.
    Plug offline: one of its plugs dropped out, for an automation that notifies you.
    Unknown while Home Assistant starts, so a plug that's still offline afterwards sets that
    automation off again.
"""

from collections.abc import Callable
from typing import Any

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
)
from homeassistant.const import EntityCategory
from homeassistant.core import CoreState, HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.start import async_at_started

from . import RolePlugEntry
from .device_contents import PARTLY_ON, PLUG_OFFLINE, RUNNING
from .entity import VirtualSwitchEntity, add_entities_for_each_switch
from .virtual_switch import VirtualSwitch

PARALLEL_UPDATES = 0
"""No limit: these only read what the virtual switch already knows."""

PLUGS_ON = "plugs_on"
PLUGS_OFF = "plugs_off"
PLUGS_OFFLINE = "plugs_offline"
STILL_STARTING = (CoreState.not_running, CoreState.starting)
OUT_OF_SERVICE = "out_of_service"
"""Automations can check this, so putting a switch away doesn't look like the appliance finishing."""


async def async_setup_entry(
    hass: HomeAssistant,
    entry: RolePlugEntry,
    add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    add_entities_for_each_switch(entry, add_entities, binary_sensor_entities_for)


def binary_sensor_entities_for(virtual_switch: VirtualSwitch) -> list[BinarySensorEntity]:
    """Running, if power monitoring is on, Partly on, if it can have several plugs, and Plug offline, if it has any."""
    kinds: dict[str, Callable[[VirtualSwitch], BinarySensorEntity]] = {RUNNING: RunningSensor, PARTLY_ON: PartlyOnSensor, PLUG_OFFLINE: PlugOfflineSensor}
    return [kind(virtual_switch) for key, kind in kinds.items() if key in virtual_switch.entities_needed]


class RunningSensor(VirtualSwitchEntity, BinarySensorEntity):
    """On while the appliance draws more than the threshold for long enough."""

    _attr_device_class = BinarySensorDeviceClass.RUNNING

    def __init__(self, virtual_switch: VirtualSwitch) -> None:
        super().__init__(virtual_switch, RUNNING)

    @property
    def available(self) -> bool:
        """Unknown power means unknown running: say so rather than guess "no"."""
        return self.virtual_switch.watts is not None

    @property
    def is_on(self) -> bool:
        return self.virtual_switch.running

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Off because it finished, or because the switch was put away? Not "unavailable" for the
        second: that sets off people's "a device has dropped out" automations."""
        return {OUT_OF_SERVICE: not self.virtual_switch.in_service}


class PartlyOnSensor(VirtualSwitchEntity, BinarySensorEntity):
    """On while some plugs are on and some are off."""

    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _unrecorded_attributes = frozenset({PLUGS_ON, PLUGS_OFF})

    def __init__(self, virtual_switch: VirtualSwitch) -> None:
        super().__init__(virtual_switch, PARTLY_ON)

    @property
    def is_on(self) -> bool:
        return all(self.virtual_switch.plugs_on_and_off)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Which ones, so an automation can name them."""
        on, off = self.virtual_switch.plugs_on_and_off
        return {PLUGS_ON: on, PLUGS_OFF: off}


class PlugOfflineSensor(VirtualSwitchEntity, BinarySensorEntity):
    """On as soon as any of its plugs is offline. An automation decides how long is too long."""

    _attr_device_class = BinarySensorDeviceClass.PROBLEM
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _unrecorded_attributes = frozenset({PLUGS_OFFLINE})

    def __init__(self, virtual_switch: VirtualSwitch) -> None:
        super().__init__(virtual_switch, PLUG_OFFLINE)

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        self.async_on_remove(async_at_started(self.hass, self._home_assistant_started))

    @callback
    def _home_assistant_started(self, _hass: HomeAssistant) -> None:
        self._refresh()

    @property
    def is_on(self) -> bool | None:
        """Automations only notice it turning on once they're listening, which they all are when
        Home Assistant has started. Plugs may also need until then to load."""
        if self.hass.state in STILL_STARTING:
            return None
        return bool(self.virtual_switch.plugs_offline)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return {PLUGS_OFFLINE: self.virtual_switch.plugs_offline}
