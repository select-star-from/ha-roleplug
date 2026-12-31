"""What a plug that's a light can do, and how bright it is now.

WHAT THIS DOES
    Reads each light among the plugs. What one can do is kept by Home Assistant while the light is
    offline or hasn't loaded yet, so the virtual light doesn't lose its dimming meanwhile.
READS
    The lights' states and the entity registry.
WRITES
    Nothing.
"""

from homeassistant.components.light import DOMAIN as LIGHT
from homeassistant.components.light import (
    LightEntityCapabilityAttribute,
    LightEntityFeature,
    LightEntityStateAttribute,
)
from homeassistant.const import ATTR_SUPPORTED_FEATURES
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry

from .dimming import PlugLight, can_dim
from .plug_commands import kind_of_plug
from .switch_state import PLUG_IS_ON


def read_light(hass: HomeAssistant, entity_id: str) -> PlugLight:
    state = hass.states.get(entity_id)
    attributes = state.attributes if state else {}
    registered = entity_registry.async_get(hass).async_get(entity_id)
    remembered = (registered.capabilities or {}) if registered else {}
    color_modes_key = LightEntityCapabilityAttribute.SUPPORTED_COLOR_MODES
    color_modes = attributes.get(color_modes_key) or remembered.get(color_modes_key) or []
    features = attributes.get(ATTR_SUPPORTED_FEATURES) or (registered.supported_features if registered else 0)
    return PlugLight(
        is_on=state is not None and state.state == PLUG_IS_ON,
        can_dim=can_dim(color_modes),
        can_fade=bool(features & LightEntityFeature.TRANSITION),
        brightness=attributes.get(LightEntityStateAttribute.BRIGHTNESS),
    )


def lights_among(hass: HomeAssistant, plugs: list[str]) -> list[PlugLight]:
    return [read_light(hass, plug) for plug in plugs if kind_of_plug(plug) == LIGHT]
