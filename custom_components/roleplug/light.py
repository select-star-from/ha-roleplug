"""Light entity: the virtual switch itself, when "Show in Home Assistant as" is Light.

WHAT THIS DOES
    The same as the switch in switch.py, but as a light, which suits lamps and
    decorations (voice assistants and light cards treat it as a light).
    It can dim while at least one plug behind it can, and fade the same way. The others just turn on.
"""

from typing import Any

from homeassistant.components.light import (
    ColorMode,
    LightEntity,
    LightEntityFeature,
    LightServiceArgument,
)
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
    """What it can do follows the plugs, so it may change while Home Assistant runs."""

    def __init__(self, virtual_switch: VirtualSwitch) -> None:
        super().__init__(virtual_switch, THE_SWITCH)

    @property
    def available(self) -> bool:
        return self.virtual_switch.state is not SwitchState.UNAVAILABLE

    @property
    def is_on(self) -> bool:
        return self.virtual_switch.state is SwitchState.ON

    @property
    def color_mode(self) -> ColorMode:
        return ColorMode.BRIGHTNESS if self.virtual_switch.can_dim else ColorMode.ONOFF

    @property
    def supported_color_modes(self) -> set[ColorMode]:
        return {self.color_mode}

    @property
    def supported_features(self) -> LightEntityFeature:
        return LightEntityFeature.TRANSITION if self.virtual_switch.can_fade else LightEntityFeature(0)

    @property
    def brightness(self) -> int | None:
        return self.virtual_switch.brightness

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return {"plugs": self.virtual_switch.plug_states}

    async def async_turn_on(self, **kwargs: Any) -> None:
        await self.virtual_switch.turn_on(kwargs.get(LightServiceArgument.BRIGHTNESS), kwargs.get(LightServiceArgument.TRANSITION))

    async def async_turn_off(self, **kwargs: Any) -> None:
        await self.virtual_switch.turn_off(kwargs.get(LightServiceArgument.TRANSITION))
