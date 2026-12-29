"""Light entity: the virtual switch itself, when "Show in Home Assistant as" is Light.

WHAT THIS DOES
    The same as the switch in switch.py, but as an on/off light, which suits lamps
    and decorations (voice assistants and light cards treat it as a light).
"""

from typing import Any

from homeassistant.components.light import ColorMode, LightEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import RolePlugEntry
from .device_contents import THE_SWITCH, entities_this_switch_needs
from .entity import TheSwitchItself, add_entities_for_each_switch
from .switch_state import SwitchState
from .virtual_switch import VirtualSwitch

PARALLEL_UPDATES = 0
"""No limit: with one, a light inside another could end up waiting for itself."""

THIS_PLATFORM = "light"


async def async_setup_entry(
    hass: HomeAssistant,
    entry: RolePlugEntry,
    add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    add_entities_for_each_switch(entry, add_entities, light_entities_for)


def light_entities_for(virtual_switch: VirtualSwitch) -> list[LightEntity]:
    """The light, if this virtual switch is shown as one."""
    if entities_this_switch_needs(virtual_switch.settings).get(THE_SWITCH) == THIS_PLATFORM:
        return [TheVirtualLight(virtual_switch)]
    return []


class TheVirtualLight(TheSwitchItself, LightEntity):
    """On/off only: plugs can't dim."""

    _attr_color_mode = ColorMode.ONOFF
    _attr_supported_color_modes = {ColorMode.ONOFF}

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
        return {"plugs": self.virtual_switch.plug_states}

    async def async_turn_on(self, **kwargs: Any) -> None:
        await self.virtual_switch.turn_on()

    async def async_turn_off(self, **kwargs: Any) -> None:
        await self.virtual_switch.turn_off()
